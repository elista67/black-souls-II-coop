# Как установить и играть / How to install and play

[Русский](#русский) · [English](#english) · [На главную / Home](README.md)

## Русский

### 1. Подготовь игру

- Скачай [мод](https://github.com/elista67/black-souls-II-coop/archive/refs/heads/main.zip) и распакуй его, например в `D:\BS2-Coop`.
- Сделай отдельную копию своей игры, чтобы оригинал и сохранения остались нетронутыми.
- Установи [загрузчик модов Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0) v1.0.0 в эту копию игры.
- Если на компьютере нет Python, установи его. Для тестов использовался Python 3.14.

Пока мод поддерживает только одну проверенную сборку игры. Если появится ошибка совместимости, не пытайся обойти её. [Подробности проверки сборки здесь.](TECHNICAL.md#русский)

### 2. Установи и запусти мод без команд

Открой `Start-Coop.cmd` в распакованной папке мода. Появятся простые вопросы на русском и английском:

1. Выбери роль: `1` — хост, `2` — гость.
2. Введи или вставь путь к папке игры.
3. Выбери `1` для установки/обновления или `2` для запуска уже установленного мода.
4. Подтверди, что игра закрыта. Если выбрал установку, после неё можно сразу запустить игру.
5. Введи частный IP хоста, имя и одинаковый пароль сессии. Пароль виден при вводе — не показывай его посторонним. Папку данных можно оставить автоматической (просто нажми Enter).

Хост запускается первым. Гость подключается после него. Если нужна подробная ручная установка или проверка загрузчика, открой дополнительные шаги ниже.

<details>
<summary>Дополнительная инструкция с командами</summary>

Здесь и дальше примеры путей — просто примеры. Подставляй папку, где у тебя находится игра. Закрой игру, открой PowerShell в распакованной папке мода.

Если загрузчик установлен, но моды не загружаются, сначала проверь порядок загрузчика этой командой:

```powershell
.\scripts\Repair-LoaderOrder.ps1 -GameFolder "D:\Games\BS2-host"
```

Если проверка прошла успешно и написано, что необходима перестановка, добавь в конец команды `-Apply`. Если порядок уже правильный, ничего не нужно менять. Скрипт поддерживает только проверенную сборку и сохраняет резервную копию.

**Хост** (тот, кто создаёт игру):

```powershell
python install_mods.py host --game "D:\Games\BS2-host" --confirmed-closed
```

**Гость** (тот, кто подключается):

```powershell
python install_mods.py guest --game "D:\Games\BS2-guest" --confirmed-closed
```

### 3. Подключитесь друг к другу

Для совместной игры нужна одна локальная сеть или защищённая частная VPN-сеть. Узнайте частный IP-адрес компьютера хоста (например, в настройках вашей VPN). У обоих игроков в командах ниже должен быть **один и тот же IP хоста**. Адрес `192.168.1.50` — только пример, не реальный адрес твоего компьютера.

Хост запускается первым:

```powershell
python network/portable_session.py host --game "D:\Games\BS2-host" --work "D:\BS2-Coop-host" --address 192.168.1.50 --trusted-private-network
```

Гость запускается после хоста:

```powershell
python network/portable_session.py guest --game "D:\Games\BS2-guest" --work "D:\BS2-Coop-guest" --address 192.168.1.50 --trusted-private-network
```

Обоим нужно ввести одинаковый пароль сессии, не короче 12 символов. В окне загрузчика нажмите «ОК». После выбора героя и выхода из начальной зоны общий прогресс гостя включается автоматически. Игроки могут ходить по разным локациям. F8 включает/выключает следование за хостом; метка справа сверху показывает ON или OFF. F9 остаётся ручным включением общего прогресса.

**Важно:** пока не проверено подключение с двух физических ПК. Не открывай сетевой порт на роутере или в Интернет. Для удалённой игры нужен зашифрованный частный VPN, а не публичная сеть. Оба игрока обязаны использовать одинаковую версию мода.

</details>

### Участие в бою

Если второй игрок стоит на расстоянии до 5 клеток, он автоматически вступает в бой. Если дальше — остаётся на карте. Подойди к метке `BATTLE`, чтобы присоединиться к уже начатому сражению. Для побега используй обычную команду Escape на своём ходу. После побега можно вернуться, сначала отойдя за пределы радиуса: после этого подойди обратно. Если другой игрок всё ещё выбирает действие, вступление дождётся безопасной границы хода. На разных картах можно одновременно сражаться отдельно: гость поддерживает 32 проверенных боевых события. После боя гостя дождись завершения боя хоста, чтобы зафиксировать результат. Побег не выдаёт награду; при поражении гостя выполняется оригинальный сценарий гибели и возрождения (при несовместимом сценарии — безопасный возврат с 1 HP). Вступить в самостоятельный бой гостя хост пока не может. На одной карте игроки могут начать отдельные бои с разными врагами в любом порядке, если находятся дальше 5 клеток друг от друга. Метка `GUEST BATTLE` показывает отдельный бой гостя; хост пока не может вступить в него. В совместном бою погибший игрок наблюдает без команд, пока другой сражается. Raise восстанавливает участие; если напарник побеждает без воскрешения, погибший возрождается у своего костра и теряет души. При сбое синхронизации гостя мод удерживает восстановление до подтверждения. При общей гибели в проверенных боевых событиях каждый игрок проходит собственное возрождение. Окно можно свернуть: в тестах бой и синхронизация продолжались.

### 4. Сохранение и обновление

- Хост нажимает F5, чтобы создать отдельное кооп-сохранение. Обычные сейвы при этом не заменяются.
- Для загрузки кооп-сейва хост добавляет к команде запуска `--resume-checkpoint` и имя сохранения из папки `checkpoints`.
- Если гость вышел, а хост ещё в игре, гость может попробовать заново запустить команду с `--reconnect`.
- При обновлении мода для той же роли сначала закрой игру и добавь к команде установки `--update`. Не смешивай моды хоста и гостя в одной папке.

Если есть проблема, сообщи версию мода, кто был хостом, что происходило в игре и на каком шаге возникла ошибка. Не отправляй файлы игры, секретные пароли и токены подключения.

---

## English

### 1. Prepare the game

- [Download the mod](https://github.com/elista67/black-souls-II-coop/archive/refs/heads/main.zip) and extract it, for example to `D:\BS2-Coop`.
- Make a separate copy of your own game to protect the original and your saves.
- Install [Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0) v1.0.0 in that game copy.
- If you do not have Python installed, install it. Python 3.14 was used for testing.

At this stage the mod only supports one tested game build. If the compatibility check fails, do not bypass it. [Build verification details.](TECHNICAL.md#english)

### 2. Install and start without typing commands

Double-click `Start-Coop.cmd` in the extracted mod folder. It asks a few simple questions in English and Russian:

1. Choose role: `1` host, `2` guest.
2. Enter or paste your game folder path.
3. Choose `1` to install/update or `2` to start an installed mod.
4. Confirm the game is closed. After installation, you can start immediately.
5. Enter the private host IP, player name, and matching session password. The password is visible as you type; keep it private. Leave the work folder blank for the automatic location.

The host starts first; the guest joins afterwards. If you need a manual install or loader-order check, expand the advanced steps below.

<details>
<summary>Advanced command-line guide</summary>

All paths below are examples. Replace them with your own game folder. Close the game and open PowerShell in the extracted mod folder.

If the loader is installed but mods do not load, run this loader-order check:

```powershell
.\scripts\Repair-LoaderOrder.ps1 -GameFolder "D:\Games\BS2-host"
```

If the check succeeds and reports that reordering is needed, add `-Apply` to the end of the command. If the order is already correct, leave it unchanged. The script accepts only the tested build and keeps a backup.

**Host** (the person starting the game):

```powershell
python install_mods.py host --game "D:\Games\BS2-host" --confirmed-closed
```

**Guest** (the person joining):

```powershell
python install_mods.py guest --game "D:\Games\BS2-guest" --confirmed-closed
```

### 3. Connect to each other

You need the same local network or a secure private VPN. Find the host's private IP address (for example in your VPN settings). Both launch commands must contain **the same host IP**. `192.168.1.50` is just an example, not your actual address.

The host starts first:

```powershell
python network/portable_session.py host --game "D:\Games\BS2-host" --work "D:\BS2-Coop-host" --address 192.168.1.50 --trusted-private-network
```

The guest starts after the host:

```powershell
python network/portable_session.py guest --game "D:\Games\BS2-guest" --work "D:\BS2-Coop-guest" --address 192.168.1.50 --trusted-private-network
```

Enter the same session password on both PCs (at least 12 characters). Click OK in the loader window. Shared guest progress activates automatically after choosing a character and leaving the introductory area. Players can explore different maps. F8 toggles optional host following; the upper-right indicator shows ON/OFF. F9 remains a manual shared-progress option.

**Important:** a two-physical-PC session has not yet been verified. Do not expose the game port to the Internet or forward it on your router. For remote play use an encrypted private VPN. Both players must use the same mod version.

</details>

### Joining and escaping battles

If the other player is within 5 tiles, they join automatically. If farther away, they remain on the map. Approach the `BATTLE` marker to join an ongoing fight. Use Escape on your own turn to flee. To rejoin after fleeing, first leave the battle radius and then return. If the other player is choosing an action, joining waits for a safe point. On different maps the players can fight separately (32 reviewed guest battle events). The guest result is finalized when the host finishes its fight. Escape awards no loot; the guest defeat runs the original death and respawn sequence (safe 1 HP fallback if the sequence is incompatible). The host cannot yet join a guest-owned fight; on the same map separated players can start different fights in either order (more than five tiles apart). The `GUEST BATTLE` marker identifies the independent guest fight. In a shared fight, a dead player spectates without commands while the other continues. Raise restores participation; if the partner wins without revival, the dead player respawns at their bonfire and loses souls. A guest sync failure holds recovery until confirmed. When both players are defeated in a reviewed encounter, each runs their own native respawn sequence. Both clients were tested continuing combat and sync while minimized.

### 4. Saving and updating

- The host presses F5 to save a separate co-op checkpoint. Ordinary saves are not overwritten.
- To resume, add `--resume-checkpoint` and the checkpoint name from the `checkpoints` folder to the host launch command.
- If the guest leaves while the host is still playing, the guest can try starting again with `--reconnect`.
- To update the mod for the same role, close the game and add `--update` to the install command. Do not mix host and guest mods in one game copy.

If something goes wrong, report the mod version, host/guest role, what happened, and the step where it failed. Do not upload game files, passwords, or connection tokens.
