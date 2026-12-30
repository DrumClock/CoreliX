# Vypnutí Raspberry + MKS PWC, deska přes CAN

Vyplněno pro **BTT Octopus**. Zkontroluj jen pin pípáku.

**Co se stane po `M81`:** vychladnutí → odpočet 10 s → vypnutí Raspberry → 3 krátká pípnutí → PWC odpojí proud.

---

## 1. Zjisti desku a pin

V konfiguraci tiskárny (Mainsail, soubory `.cfg`) najdi:

```ini
[mcu]
canbus_uuid: 48e296f74d26

[output_pin PS_ON]
pin: PE11

[output_pin beeper]
pin: PE8
```

| Hodnota | Kde ji vzít |
|---|---|
| `UUID` | `canbus_uuid` v sekci `[mcu]` |
| `PIN` | `pin` v sekci `[output_pin PS_ON]` |
| `PIPAK` | `pin` v sekci `[output_pin beeper]`, bez pípáku nech prázdné |
| `RYCHLOST` | číslo za `bitrate`, vypíše příkaz níže |

Rychlost CAN zjistíš přes SSH:

```bash
ip -details link show can0
```

Pin piš bez znaků `^` a `!`. Ber skutečný název (`PL4`), ne alias (`ar45` nebo `EXP1_1`).

### Je pípák aktivní?

V konzoli Mainsailu, po jednom:

```
SET_PIN PIN=beeper VALUE=1
```

```
SET_PIN PIN=beeper VALUE=0
```

- **Souvislý tón:** aktivní, doplň jeho pin do `PIPAK`.
- **Lupnutí nebo ticho:** pasivní, nech `PIPAK=` prázdné. Vypínání funguje i bez něj.

---

## 2. Vytvoř skript

Přes SSH, tiskárna je studená a netiskne.

**2.1** Zadej heslo:

```bash
sudo -v
```

**2.2** Vlož celý blok najednou. U jiné desky změň jen hodnoty nahoře, kolem `=` nesmí být mezery:

```bash
sudo tee /usr/lib/systemd/system-shutdown/pwc-off >/dev/null <<'EOF'
#!/bin/sh
UUID=48e296f74d26
PIN=PE11
PIPAK=PE8
RYCHLOST=1000000

[ "$1" = "poweroff" ] || exit 0
sync
ip link set can0 type can bitrate $RYCHLOST 2>/dev/null
ip link set can0 up 2>/dev/null
(
  if [ -n "$PIPAK" ]; then
    sleep 3
    for i in 1 2 3; do
      echo "set_digital_out pin=$PIPAK value=1"; sleep 0.15
      echo "set_digital_out pin=$PIPAK value=0"; sleep 0.15
    done
  fi
  for i in $(seq 40); do echo "set_digital_out pin=$PIN value=0"; sleep 1; done
) | timeout 45 /home/pi/klippy-env/bin/python /home/pi/klipper/klippy/console.py -c can0 -i 100 $UUID
EOF
sudo chmod +x /usr/lib/systemd/system-shutdown/pwc-off
```

**2.3** Vyzkoušej. Raspberry se vypne, 3× pípne a PWC do minuty odpojí proud:

```bash
sudo poweroff
```

---

## 3. Uprav makro

Až když zkouška 2.3 funguje. V souboru `M80_M81_power_supply.cfg` najdi `[gcode_macro _POWER_SUPPLY_OFF]`.

Původní řádek:

```ini
    SET_PIN PIN=PS_ON VALUE=0
```

nahraď tímto:

```ini
    {action_call_remote_method("shutdown_machine")}
```

Ulož, dej **Firmware Restart** a vyzkoušej `M81`.

---

## Poznámky

- **Proud zůstal zapnutý:** počkej, až zelená LED na Raspberry přestane blikat, vytáhni zástrčku a zkontroluj hodnoty ve skriptu.
- **Nepípne, ale vypne se:** zkontroluj `PIPAK`. Vypnutí proudu na pípnutí nezávisí.
- **Pin nehádej.** Špatný může sepnout něco jiného, třeba topení.
- **S horkým hotendem vypínej přes `M81`.** Shutdown v Mainsailu nečeká na vychladnutí.
- **Po nové instalaci systému** zopakuj jen bod 2.
