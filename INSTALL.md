# Как установить и играть / How to install and play

> **v0.55-alpha — экспериментальная альфа-версия (предварительный исходный код).** Для прежней поддерживаемой сборки сохраняется обычная установка. Полная игра 1.4 распознаётся экспериментальным профилем, но штатный установщик и запуск пока её не поддерживают. В отдельных контролируемых нативных тестах удалось пройти выбор разных классов, получить исходные личные награды, подключить игроков и пройти по карте независимо с выключенным F8. Финальное завершение теста не прошло. В ручной сессии пользователь наблюдал двух игроков онлайн на карте 1, но тестовая оснастка завершилась ошибкой файла, поэтому это не полный тест. Полная сюжетная кампания, бои, обычный запуск и Steam не квалифицированы.

> **v0.55-alpha — experimental alpha (source preview).** The standard installation remains available for the previously supported build. Full game 1.4 is recognized by an experimental profile, but its normal installer and launcher are not supported yet. Separately supervised native tests reached different original classes, personal original rewards, co-op join and independent movement with F8 off; the final test closure failed. In a separate manual session the user observed both players online on map 1, but the test harness ended with a file error, so this is not a complete test. The full campaign, battles, normal launch and Steam are not qualified.

[Русский](#русский) · [English](#english) · [На главную / Home](README.md)

## Русский

### 1. Подготовь игру

- Скачай [мод](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.55-alpha.zip) и распакуй его, например в `D:\BS2-Coop`.
- Сделай отдельную копию своей игры, чтобы оригинал и сохранения остались нетронутыми.
- Установи [загрузчик модов Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0) v1.0.0 в эту копию игры.
- Если на компьютере нет Python, установи его. Для тестов использовался Python 3.14.

Пока мод поддерживает только одну проверенную сборку игры. Если появится ошибка совместимости, не пытайся обойти её. [Подробности проверки сборки здесь.](TECHNICAL.md#русский)

### 2. Установи и запусти мод без команд

Открой `Start-Coop.cmd` в распакованной папке мода. Появятся простые вопросы на русском и английском:

1. Выбери роль: `1` — хост, `2` — гость.
2. Введи или вставь путь к папке игры.
3. Выбери `1` для установки/обновления или `2` для запуска уже установленного мода. Если нужно только проверить файлы и подключение, выбери `3` — диагностика.
4. Подтверди, что игра закрыта. Если выбрал установку, после неё можно сразу запустить игру.
5. Введи частный IP хоста, имя и одинаковый пароль сессии. Пароль виден при вводе — не показывай его посторонним. Папку данных можно оставить автоматической (просто нажми Enter).

**Экспериментальный бой гостя (включить у обоих)** — точное название дополнительного переключателя в графическом запускаторе. В консоли на вопрос «Экспериментальный бой, начатый гостем» оба игрока отвечают `y`, либо оба оставляют `n`/Enter для обычного режима. Настройка выключена по умолчанию; она должна совпадать у обоих игроков. Не меняй её посреди сессии.

Хост запускается первым. Гость подключается после него. Если нужна подробная ручная установка или проверка загрузчика, открой дополнительные шаги ниже.

**Диагностика подключения.** В консоли выбери действие `3`, в графическом запускаторе — кнопку «Диагностика подключения / Connection diagnostics». Проверка читает только выбранные локальные файлы игры/мода: архив, необходимые скрипты, сведения установщика и, при наличии подходящих сведений, точные хэши модулей. Не устанавливает и не запускает игру. Для гостя можно отдельно согласиться проверить **один** указанный частный IP хоста и игровой порт (в запускаторе 38765). Если сетевая проверка не нужна, ответь `n`/Enter или «Нет». Пароль не нужен; не выполняется вход в сессию и не занимается место игрока. Ответ TCP-порта не гарантирует, что это наш мод, совпадают версии/режимы или разрешён вход. Если адрес не отвечает, проверь хоста и доверенную сеть/VPN; причина точно не установлена. Для хоста доступны локальные проверки. Не открывай порт публично, не отключай защиту.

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

Если запуск сообщает, что версия или файлы мода не совпадают, закрой игру и выбери «Установить / обновить» в запускаторе. Не копируй скрипты между ролями вручную.

Панель напарника показывает HP/MP, локацию и связь. Ctrl+F6 — сюда, Shift+F6 — опасность, Ctrl+Shift+F6 — жди. Сигнал виден на той же карте, исчезает сам; обычная F6 не меняется.

Если локальная проверка успешна, диагностика показывает два коротких кода (сеанса и пакета). Сравни их у обоих игроков: роли должны отличаться, коды и режим — совпадать. Если коды разные, обнови мод у обоих. Совпадение кодов не гарантирует подключение и не доказывает подлинность файлов.

При необходимости можно проверить, обновляется ли игра в выбранном состоянии окна. Закрой тестовую копию игры и создай пустой файл `Mods\bs2_coop_background_monitor\background-monitor-on.txt` в её папке. Запусти игру и выполни в распакованной папке мода:

```powershell
python network/background_diagnostics.py --game "D:\Games\BS2-host" --seconds 2
```

Укажи свою папку игры. Отчёт показывает только локальное обновление карты, боя или графики, не сетевую связь и не причины задержки. Это не исправление сворачивания. Для отключения закрой игру и удали только созданный пустой файл.

Для теста экспериментального режима добавь `--reverse-alpha` в конец обеих команд выше (хоста и гостя). Для обычной игры не добавляй этот параметр. Режимы не смешиваются.

Обоим нужно ввести одинаковый пароль сессии, не короче 12 символов. В окне загрузчика нажмите «ОК». Начав новую игру, каждый самостоятельно вводит имя, выбирает класс и проходит всё родное вступление. На первой спокойной карте гость может нажать F9, чтобы включить общий прогресс; на последующих безопасных картах он также может включиться автоматически. До конца вступления F8 и F9 не включают кооператив. Затем игроки могут ходить по разным локациям. F8 включает/выключает следование за хостом, по умолчанию оно выключено; метка справа сверху показывает ON или OFF. Не выбирай другой класс при повторном входе в уже начатую сессию: несовпадающий персонаж не будет импортировать прежний прогресс или инвентарь.

**Важно:** пока не проверено подключение с двух физических ПК. Не открывай сетевой порт на роутере или в Интернет. Для удалённой игры нужен зашифрованный частный VPN, а не публичная сеть. Оба игрока обязаны использовать одинаковую версию мода.

</details>

### Участие в бою

**v0.48:** в двух проверенных боях хоста с превращением противника (карта 51, событие 16; карта 53, событие 19; отряд 4) гостю не нужно перезапускать бой. Останься рядом или подойди к отметке BATTLE на расстояние до пяти клеток уже после превращения. Спрайт и новое меню действий обновятся автоматически. Для обоих игроков установи одинаковую v0.50; экспериментальный режим боя гостя для этих двух проверок не нужен. Остальные трансформирующиеся боссы пока не подтверждены.

Если бой начинает хост и гость стоит на расстоянии до 5 клеток, гость автоматически вступает в бой. Если дальше — остаётся на карте. Подойди к метке `BATTLE`, чтобы присоединиться к уже начатому сражению. Для побега используй обычную команду Escape на своём ходу. После побега можно вернуться, сначала отойдя за пределы радиуса: после этого подойди обратно. Если другой игрок всё ещё выбирает действие, вступление дождётся безопасной границы хода. На разных картах можно одновременно сражаться отдельно: гость поддерживает 32 проверенных боевых события. После боя гостя дождись завершения боя хоста, чтобы зафиксировать результат. Побег не выдаёт награду; при поражении гостя выполняется оригинальный сценарий гибели и возрождения (при несовместимом сценарии — безопасный возврат с 1 HP). На одной карте игроки могут начать отдельные бои с разными врагами в любом порядке, если находятся дальше 5 клеток друг от друга. Метка `GUEST BATTLE` показывает отдельный бой гостя. В обычном режиме хост в самостоятельный бой гостя не вступает. В совместном бою погибший игрок наблюдает без команд, пока другой сражается. Raise восстанавливает участие; если напарник побеждает без воскрешения, погибший возрождается у своего костра и теряет души. При сбое синхронизации гостя мод удерживает восстановление до подтверждения. При общей гибели в проверенных боевых событиях каждый игрок проходит собственное возрождение. Окно можно свернуть: в тестах бой и синхронизация продолжались.

**Экспериментальный режим (у обоих включён):** в девяти проверенных встречах: карта 51 (события 13/14, отряд 1), карта 37 (событие 8, отряды 65/66/67/68/69/70) и карта 53 (событие 15, отряд 8) гость начинает бой, а хост подходит на расстояние до пяти клеток от маркера боя. Вступление ждёт безопасной границы хода. Пока поддерживаются атака/защита, навыки №9/14/15/25/28/30/33/34 и предмет №1, а не все команды игры; раздельный побег экспериментален. Победа в таком бою и раздельный побег подтверждены в реальных клиентах. Вне этих девяти проверенных встреч хост не может вступить в отдельный бой гостя. Отряд 70 (три противника) проверен с навыком №9 и наградой по 900 душ каждому игроку. Отряд 8 карты 53 проверен только в событии 15, обычная ветка: один противник, награда по 250 душ каждому. Автоматическое продолжение незавершённого боя после обрыва связи не подтверждено.

- На карте 51 (событие 95) оба игрока видят исходное меню из шести вариантов. Хост выбирает одну награду, которую получают оба ровно один раз. При потере связи до подтверждения выдача блокируется.
- Если гость отключился после синхронизации, хост может продолжить игру и нажать F5 в безопасном состоянии при выключенном автосохранении. Игра гостя должна быть подключена повторно к тому же работающему сеансу; незавершённый бой не восстанавливается автоматически.
- Проверены F5 после сюжетной награды, восстановление мира, позиции хоста и раздельных сумок/состояний персонажей с заново запущенным гостем, без повторной выдачи. Старое проверенное кооп-сохранение из 89 ключей также загружается; позиция гостя не сохраняется.


В v0.44 в экспериментальном бою гостя добавлены отряд 68 на карте 37 (событие 8) и навык №9: гарантированное попадание по всем живым противникам без расхода MP/TP. Проверена нативная победа, по 300 душ каждому.

**v0.53 - третий костёр:** на карте 53 активируется для обоих игроков, каждый затем отдыхает отдельно в обычном игровом меню. Проверены новое F5-сохранение из 95 ключей и загрузка прежнего 93-ключевого кооп-сейва. Личные точки возрождения при отдыхе напарника не меняются. Перезапуск гостя не гарантирует сохранение его координат и личной точки возрождения. Поддерживаются только три проверенных костра в прежней игровой сборке (карты 29, 37, 53); полная игра 1.4 пока не поддерживается.

**v0.51 - второй костёр:** на карте 37 активируется для обоих игроков, затем каждый отдыхает отдельно. Новый кооп-сейв из 93 ключей загружается; проверенный прежний сейв из 91 ключа поддерживается. Третий костёр проверен в v0.53.

**v0.49 — костёр:** на карте 29 хост открывает костёр для обоих, либо гость взаимодействует с ним рядом с хостом. После открытия каждый отдельно выбирает отдых в обычном игровом меню; состояние напарника не меняется. Дополнительные костры добавлены в v0.51 и v0.53. Прежний проверенный 90-ключевой кооп-сейв загружается; точка возрождения гостя после перезапуска отдельно не гарантируется.

### 4. Сохранение и обновление

Запуск и обновление одной копии игры теперь блокируются, если эта копия уже открыта или занята другой операцией. При остановке сетевого моста игра не закрывается автоматически. Закрой игру вручную перед новым запуском.

- Хост нажимает F5, чтобы создать отдельное кооп-сохранение, только после завершения боя и синхронизации состояния. Обычные сейвы при этом не заменяются. В экспериментальном режиме F5 во время активного боя отклоняется; создание сохранения после боя проверено, в контролируемом нативном тесте после перезапуска точно восстановлены раздельные сумки и состояние персонажей хоста и гостя без повторной выдачи награды.
- Хост выбирает сохранение при запуске: «Новая сессия / New session» или проверенный кооп-сейв с датой, номером карты и координатами X/Y. В консоли выбери номер строки (Enter/0 — новая сессия, N/P — следующая/предыдущая страница, R — обновить, M — ручной ввод ID, Q — отмена). В графическом запускаторе поле «Кооп-сейв / Checkpoint», кнопки «Список / List» и «Ещё / More». Ручной ввод точного имени `coop-...` остался. Подтверди «Загрузить именно это сохранение?». Гость сейв отдельно не выбирает.
- При ручном запуске хост по-прежнему может добавить `--resume-checkpoint` и точное имя из папки `checkpoints`. Меню проверяет три файла (`.json`, `.tsv`, `.rvdata2`) и их согласованность. Перед нативной загрузкой проверяются размер и SHA-256 файла сохранения; если сохранение изменилось или повреждено, оно не загружается. Используй только собственные доверенные сейвы; хэш подтверждает целостность, а не происхождение. Позиция гостя до выхода не сохраняется.
- Хост может включить экспериментальное автосохранение в запускаторе или добавить `--autosave` только к команде хоста. По умолчанию выключено. Новое отдельное сохранение создаётся не чаще раза в 5 минут после устойчивого спокойного состояния обоих игроков. При движении, бое, диалоге или обрыве связи сохранение откладывается; в режиме автосохранения ручная F5 также требует спокойного состояния. Возобновление игры только по явному выбору сохранения.
- Если гость вышел, а хост ещё в игре, гость может попробовать заново запустить команду с `--reconnect`.
- При обновлении мода для той же роли сначала закрой игру и добавь к команде установки `--update`. Не смешивай моды хоста и гостя в одной папке.

Если есть проблема, сообщи версию мода, кто был хостом, что происходило в игре и на каком шаге возникла ошибка. Не отправляй файлы игры, секретные пароли и токены подключения.

---

## English

### 1. Prepare the game

- [Download the mod](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.55-alpha.zip) and extract it, for example to `D:\BS2-Coop`.
- Make a separate copy of your own game to protect the original and your saves.
- Install [Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0) v1.0.0 in that game copy.
- If you do not have Python installed, install it. Python 3.14 was used for testing.

At this stage the mod only supports one tested game build. If the compatibility check fails, do not bypass it. [Build verification details.](TECHNICAL.md#english)

### 2. Install and start without typing commands

Double-click `Start-Coop.cmd` in the extracted mod folder. It asks a few simple questions in English and Russian:

1. Choose role: `1` host, `2` guest.
2. Enter or paste your game folder path.
3. Choose `1` to install/update or `2` to start an installed mod. Choose `3` for diagnostics only.
4. Confirm the game is closed. After installation, you can start immediately.
5. Enter the private host IP, player name, and matching session password. The password is visible as you type; keep it private. Leave the work folder blank for the automatic location.

**Experimental guest-start battle (both players)** is the exact label of the extra checkbox in the graphical launcher. In the console, both players answer `y` to “Experimental guest-started battle” or both leave `n`/Enter for normal mode. This option is off by default and must match on both peers. Do not change it mid-session.

The host starts first; the guest joins afterwards. If you need a manual install or loader-order check, expand the advanced steps below.

**Connection diagnostics.** Choose console action `3`, or the “Диагностика подключения / Connection diagnostics” button. This reads selected local game/mod files only: game archive, required scripts, installer metadata and, when suitable metadata is available, exact module hashes. It does not install or launch the game. The guest may separately opt in to a TCP check for **one** selected private host IP and game port (launcher port 38765). Choose `n`/Enter or No for local checks only. No password, game login or player slot is used. TCP acceptance does not prove that the endpoint is this mod, modes/builds match or login is allowed. If the check fails, check the host and trusted private LAN/VPN; the exact cause is unknown. Host diagnostics are local only. Do not expose the port publicly or disable protections.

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

If launch reports a version or file mismatch, close the game and choose Install / update in the launcher. Do not copy native scripts between roles manually.

The partner panel shows HP/MP, location and connection state. Ctrl+F6 means Here, Shift+F6 Danger, Ctrl+Shift+F6 Wait. A signal appears on the same map, expires automatically and does not change ordinary F6.

After a successful local check, diagnostics display short session and package codes. Compare them on both PCs: roles must differ; mode and both codes must match. If they differ, update both copies. Matching short codes do not prove connectivity or authenticity.

To observe whether the game updates in a chosen window state, close your disposable game copy and create an empty file named `Mods\bs2_coop_background_monitor\background-monitor-on.txt` in that game folder. Launch the game and run from the extracted mod folder:

```powershell
python network/background_diagnostics.py --game "D:\Games\BS2-host" --seconds 2
```

Substitute your actual game folder. The report observes completed local map/battle/graphics updates only, not connectivity or the cause of a pause. It does not fix minimized progression. Close the game and remove only the marker file to disable the monitor on the next launch.

For the experimental mode, append `--reverse-alpha` to **both** host and guest commands above. Omit it for normal play. The modes cannot be mixed.

Enter the same session password on both PCs (at least 12 characters). Click OK in the loader window. In a new game, each player independently enters a name, chooses a class and completes the full original introduction. On the first safe map, the guest can press F9 to enable shared progress; it can also activate automatically on later safe maps. F8 and F9 cannot activate co-op during the introduction. Players can then explore different maps. F8 toggles optional host following, which is off by default; the upper-right indicator shows ON/OFF. Do not select a different class when rejoining an existing session: a mismatched character will not import the previous progress or inventory.

**Important:** a two-physical-PC session has not yet been verified. Do not expose the game port to the Internet or forward it on your router. For remote play use an encrypted private VPN. Both players must use the same mod version.

</details>

### Joining and escaping battles

**v0.48:** in two reviewed transforming-enemy encounters started by the host (map 51, event 16; map 53, event 19; troop 4), the guest does not need to restart the fight. Stay nearby or approach the BATTLE marker within five tiles after the transformation. The sprite and fresh action menu update automatically. Install the same v0.50 on both players; the experimental guest-started mode is not needed for these two verified encounters. Other transforming bosses remain unverified.

If the host starts a fight and the guest is within 5 tiles, the guest joins automatically. If farther away, they remain on the map. Approach the `BATTLE` marker to join an ongoing fight. Use Escape on your own turn to flee. To rejoin after fleeing, first leave the battle radius and then return. If the other player is choosing an action, joining waits for a safe point. On different maps the players can fight separately (32 reviewed guest battle events). The guest result is finalized when the host finishes its fight. Escape awards no loot; the guest defeat runs the original death and respawn sequence (safe 1 HP fallback if the sequence is incompatible). On the same map separated players can start different fights in either order (more than five tiles apart). The `GUEST BATTLE` marker identifies the independent guest fight. In normal mode the host cannot join a guest-owned fight. In a shared fight, a dead player spectates without commands while the other continues. Raise restores participation; if the partner wins without revival, the dead player respawns at their bonfire and loses souls. A guest sync failure holds recovery until confirmed. When both players are defeated in a reviewed encounter, each runs their own native respawn sequence. Both clients were tested continuing combat and sync while minimized.

**Experimental mode (enabled by both):** in nine reviewed encounters: map 51 (events 13/14, troop 1), map 37 (event 8, troops 65/66/67/68/69/70) and map 53 (event 15, troop 8), the guest starts fighting and the host approaches within five tiles of the battle marker. Joining waits for a safe turn boundary. Supported inputs are attack/guard, skills #9/14/15/25/28/30/33/34 and item #1, not every game command; individual escape is experimental. Victory in a guest-started shared fight and individual escape were verified in real game clients. Outside these nine reviewed encounters, the host cannot join an independent guest fight. Troop 70 (three enemies) was verified with skill #9 and a 900-soul reward per player. Map 53 troop 8 was verified only in event 15, ordinary branch: one enemy, 250 souls for each player. Automatically continuing an unfinished fight after a connection loss is not verified.

- Map 51 (event 95): both players see the original six-option menu. The host chooses one reward, granted exactly once to both. Disconnecting before confirmation blocks the grant.
- After a synchronized guest disconnects, the host can continue playing and press F5 in a safe state with autosave off. Rejoin is verified against the same still-running session; unfinished battles are not automatically recovered.
- Verified F5 after the story reward, restoring world, host position and each player's bag/character state with a freshly launched guest, without regranting the reward. A reviewed legacy 89-key co-op checkpoint also loads; guest position is not persisted.


v0.44 adds troop 68 on map 37 (event 8) and native skill #9 in experimental guest-started battles: certain-hit, all living enemies, no MP/TP cost. Native victory verified, 300 souls per player.

**v0.53 - third bonfire:** map 53 activation is shared; each player rests separately through the original game menu. A new 95-key F5 checkpoint and loading the reviewed 93-key checkpoint were native-tested. Each player’s personal respawn location is unaffected by the other player’s rest. Guest position and personal respawn persistence across restart are not guaranteed. Only three reviewed bonfires in the previously supported build (maps 29, 37, 53); full game v1.4 is not supported.

**v0.51 - second bonfire:** map 37 activation is shared; rest remains independent. New 93-key co-op saves and reviewed 91-key legacy saves were native-tested. The third bonfire was verified in v0.53.

**v0.49 — bonfire:** on map 29, the host activates the bonfire for both players, or a nearby guest interacts to request activation through the host. After unlocking it, each player rests independently in the original menu; the partner is unaffected. Additional bonfires were added in v0.51 and v0.53. A reviewed prior 90-key co-op checkpoint loads; guest respawn persistence across restart is not guaranteed.

### 4. Saving and updating

- The host presses F5 to save a separate co-op checkpoint only after the fight and state synchronization are complete. Ordinary saves are not overwritten. In experimental mode F5 is rejected during the active fight; a post-battle checkpoint commit has been verified, while a controlled native restart test restored both separate inventories and character states exactly, without duplicate rewards.
- The host selects a save at startup: New session or a verified checkpoint showing date, map number and X/Y coordinates. In the console select a numbered row (Enter/0 = new session, N/P = next/previous page, R = refresh, M = manual ID, Q = cancel). In the graphical launcher use the Checkpoint field, List and More buttons. Manual entry of an exact `coop-...` ID remains available. Confirm “Resume this exact save?”. The guest does not select a separate save.
- The host can still append `--resume-checkpoint` and the exact ID from the `checkpoints` folder to a manual launch. The picker validates three related files (`.json`, `.tsv`, `.rvdata2`) and their consistency. Native load checks save size and SHA-256 first; a changed or damaged save is rejected. Use only your own trusted saves; a hash verifies integrity, not origin. The guest’s prior position is not persisted.
- The host may enable experimental autosave in the launcher or append `--autosave` only to the host command. Off by default. A separate checkpoint can be staged at most every five minutes after stable idle evidence from both players. Movement, combat, dialogues or disconnection defer saving; manual F5 also requires idle evidence when autosave is enabled. Resume remains an explicit choice.
- If the guest leaves while the host is still playing, the guest can try starting again with `--reconnect`.
- To update the mod for the same role, close the game and add `--update` to the install command. Do not mix host and guest mods in one game copy.
- Starting or updating the same game copy is blocked while it is open or another co-op operation holds it. If the network bridge stops, the game is not closed automatically. Close it manually before restarting.

If something goes wrong, report the mod version, host/guest role, what happened, and the step where it failed. Do not upload game files, passwords, or connection tokens.
