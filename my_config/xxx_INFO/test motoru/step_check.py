# Klipper extras modul: kontrola ztráty kroků
#
# Instalace:
#   1) zkopíruj tento soubor do  ~/klipper/klippy/extras/step_check.py
#   2) do printer.cfg přidej sekci:   [step_check]
#   3) restartuj Klipper:  sudo systemctl restart klipper
#
# Příkazy:
#   STEP_SNAPSHOT [STEPPERS=stepper_x,stepper_y]
#       uloží aktuální polohu motorů (mcu kroky)
#   STEP_COMPARE [TOLERANCE=16]
#       porovná aktuální polohu s uloženou a vypíše rozdíl
#       v mikrokrocích a mm + verdikt OK / ZTRÁTA KROKŮ

class StepCheck:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.snapshot = {}
        self.last_result = {}
        gcode = self.printer.lookup_object('gcode')
        gcode.register_command('STEP_SNAPSHOT', self.cmd_STEP_SNAPSHOT,
                               desc="Uloží polohu motorů pro kontrolu ztráty kroků")
        gcode.register_command('STEP_COMPARE', self.cmd_STEP_COMPARE,
                               desc="Porovná polohu motorů s uloženou a vypíše ztrátu kroků")

    def _get_steppers(self):
        toolhead = self.printer.lookup_object('toolhead')
        # počká na dokončení naplánovaných pohybů (stejně jako GET_POSITION)
        toolhead.get_last_move_time()
        return toolhead.get_kinematics().get_steppers()

    def cmd_STEP_SNAPSHOT(self, gcmd):
        names = [n.strip() for n in
                 gcmd.get('STEPPERS', 'stepper_x,stepper_y').split(',') if n.strip()]
        self.snapshot = {}
        for s in self._get_steppers():
            if s.get_name() in names:
                self.snapshot[s.get_name()] = s.get_mcu_position()
        if not self.snapshot:
            raise gcmd.error("STEP_SNAPSHOT: nenalezen žádný z motorů %s" % names)
        gcmd.respond_info("STEP_SNAPSHOT: " + ", ".join(
            "%s=%d" % (n, p) for n, p in sorted(self.snapshot.items())))

    def cmd_STEP_COMPARE(self, gcmd):
        if not self.snapshot:
            raise gcmd.error("STEP_COMPARE: nejdřív spusť STEP_SNAPSHOT")
        tolerance = gcmd.get_int('TOLERANCE', 16, minval=0)
        lines = ["=== KONTROLA ZTRÁTY KROKŮ (tolerance %d µkroků) ===" % tolerance]
        all_ok = True
        self.last_result = {}
        for s in self._get_steppers():
            name = s.get_name()
            if name not in self.snapshot:
                continue
            diff = s.get_mcu_position() - self.snapshot[name]
            mm = abs(diff) * s.get_step_dist()
            ok = abs(diff) <= tolerance
            all_ok = all_ok and ok
            self.last_result[name] = {'diff': diff, 'mm': mm, 'ok': ok}
            lines.append("%s: rozdíl %+d µkroků (%.3f mm) -> %s"
                         % (name, diff, mm, "OK" if ok else "ZTRÁTA KROKŮ!"))
        lines.append("VÝSLEDEK: %s" % ("OK – motory neztratily kroky" if all_ok
                                        else "ZTRÁTA KROKŮ – sniž rychlost/akceleraci"))
        gcmd.respond_info("\n".join(lines))

    def get_status(self, eventtime):
        return {'last_result': self.last_result}


def load_config(config):
    return StepCheck(config)
