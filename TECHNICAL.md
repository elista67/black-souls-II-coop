# Black Souls II Co-op — alpha

[Русский](#русский) · [English](#english)

## Русский

Неофициальный экспериментальный кооперативный мод для **Black Souls II** на двоих (Windows / RGSS3). **Это предварительная альфа-версия для тестирования, а не готовое полное прохождение или публичный сервер.**

[Список изменений](CHANGELOG.md#русский) · [Безопасность](SECURITY.md#русский)

### Что уже работает
- v0.46: оригинальное вступление карт 185/7/110/97/98/99 остаётся полностью личным. Включение коопа требует родных s102, v6 и выбранного персонажа, первой безопасной сцены после завершения оригинального интерпретатора (включая Map99/e2 после перехода на Map1). Готовность хранится только в памяти и привязана к текущей родной партии, не к новому записанному флагу. Сначала принимается персонаж гостя, затем его сумка; несовпадающий персонаж не получает прежнюю сумку или прогресс. F8 выключен по умолчанию и не переносит во вступительные карты. На Map1 остаётся ручное F9. На двух настоящих клиентах одного ПК подтверждены оригинальные классы actor3/class2 и actor9/class8, разные родные стартовые награды и независимое перемещение. Отдельно проверена загрузка созданного в тестовой копии обычного сохранения и повторное подключение к тому же сеансу: файл сохранения не изменён, прежний класс и сумка сохранены, повторной первичной выдачи нет. Это подтверждает конкретный проверенный нативный сценарий, а не все старые сейвы.
- Два настоящих клиента игры, совместное перемещение и обычный интерфейс боя. Гость управляет отдельным персонажем.
- Общие проверенные сюжетные события, диалоги и синхронные варианты выбора. Решение подтверждает хост. Добавлена проверенная цепочка событий карты 51 (95/96/97, флаги 108/109); последующие непроверенные страницы пока остаются только у хоста. Быстрые последовательные подтверждения привязаны к своему оригинальному окну выбора. Старые контрольные точки поддерживаются.
- В следующей проверенной сюжетной сцене оба игрока видят родное окно выбора, решение подтверждает хост. Оба варианта открывают следующий этап для обоих; личные переменные, предметы и перемещения остаются раздельными.
- Восемь проверенных событий диалогов на карте 53 показывают гостю выбранную хостом ветку текста; личные флаги игроков не меняются.
- Четыре этапа ещё одного сюжетного события и общая одноразовая награда: любой игрок может выполнить действие, оба получают предметы, личные инвентари раздельные. Проверены переполнение и откат.
- Добавлена ещё одна вступительная сцена NPC на карте 37; её временные эффекты остаются локальными у хоста.
- Независимый случайный лут с противников, отдельные инвентари, экипировка и души; одинаковые базовые награды за бой.
- 40 проверенных одноразовых находок на карте: один игрок подбирает предмет, оба получают одинаковую награду, находка исчезает у обоих, даже на разных картах. Подбор проверяется по координатам и исходным страницам игры; во время боя не поддерживается.
- Отдельные кооперативные сохранения и переподключение. Проверена передача всех 1150 типов предметов, оружия и брони из базы установленной игры.

- Отдельные бои на разных картах и на одной карте (в любом порядке, дистанция больше пяти клеток): 32 проверенных события, включая 20 случайных встреч и специальный пустой отряд, реальный движок гостя и хоста, передача состояния и исключительный доступ к сумке и герою. Хост применяет результат после своего боя; при поражении гостя выполняется локальный оригинальный сценарий гибели и возрождения с потерей душ. При несовместимом изменении персонажа или ошибке сценария восстанавливается безопасное состояние с 1 HP. В обычном режиме вступление хоста в локальный бой гостя не поддерживается.
- В совместном бою погибший остаётся в родном интерфейсе наблюдателем; старые команды отклоняются, оригинальный Raise возвращает управление (Raise II использует штатный выбор целей, но отдельно не проверен). Если живой напарник побеждает, а погибший не воскрес, выполняется локальный оригинальный сценарий смерти; для гостя — отдельная транзакция с проверкой состояния, штатных предметов и подтверждением обоих клиентов. Проверены отмена до подтверждения и сохранение награды после Raise. При общей гибели в проверенном оригинальном событии оба клиента выполняют личное возрождение: хост использует исходную ветку поражения, а состояние гостя резервируется до его отдельного возрождения. События с непроверенными сценариями поражения не расширены.

- Новый обратный бой: опциональный экспериментальный режим, выключен по умолчанию, требуются одинаковая версия и настройка на обоих клиентах. Нативный движок гостя ведёт бой, начатый гостем; хост вступает на безопасной границе при расстоянии до пяти клеток. Только карта 51, события 13/14, отряд 1; карта 37, событие 8, отряды 65/66/67/68/69/70, ограниченный набор команд: атака/защита, навыки №9/14/15/25/28/30/33/34, предмет №1. Не распространяется на все встречи, отряды и навыки. Проверены победа в обратном бою, победа гостя в обычном отдельном бою и раздельный побег. При незавершённой операции/разрыве связи состояние удерживается; автоматическое продолжение не гарантируется.
- F5 в активном обратном бою отклоняется: отдельный кооп-сейв допускается после завершения и синхронизации. Подтверждена фиксация сохранения после боя; в контролируемом нативном тесте после перезапуска точно восстановлены раздельные сумки и состояние персонажей хоста и гостя без повторной выдачи награды.

- Новое в v0.41: отдельное read-only меню диагностики. Проверка архива и обязательных модулей зависит от роли/экспериментального режима; сверяются метаданные установщика и, при проверяемой записи, хэши фактических скриптов с пакетом. Отсутствие проверяемых метаданных не означает подтверждённую версию. Гость по явному запросу выполняет одно строго ограниченное TCP-подключение к указанному частному числовому IP/порту с закрытием без передачи данных: без hello, пароля, токена или выделения игрового слота. Это проверка TCP, не подтверждение входа. Сообщения диагностики фиксированные; фактические известные отказы при обычной попытке входа переводятся без сырого ответа сервера. Не меняет брандмауэр, не сканирует сеть, не экспортирует адреса, пароли или токены в отчёте.
- Меню сохранений хоста читает отдельный репозиторий кооп-сейвов и показывает только проверенные поколения с датой, картой и X/Y; ручной ввод ID сохранён. Выбранное поколение повторно валидируется до запуска: метаданные, TSV и engine save образуют согласованный набор. При нативной загрузке до Marshal проверяются размер и SHA-256 исходных байтов. В контролируемых нативных тестах подтверждены точное восстановление у обоих клиентов и отказ для повреждённого, отсутствующего или неверного по размеру файла. Это проверка целостности, не аутентичности; загружай только свои доверенные сохранения. Позиция гостя до выхода не сохраняется.

- v0.42: панель и сигналы карты не меняют игровой прогресс, используют числовые координаты/HP/MP; название берётся локально из проверенных данных карты, иначе номер. TTL сигнала и потеря связи проверены. F6 без модификаторов сохраняет обычное действие.
- В v0.42 проверены события карты 1/e6 p0/p1/p3, синхронизация диалога p3 без личных предметов и перемещения; приватные/устаревшие ветки блокируются. Карта 37/e8: точные отряды 66/67, индекс живой цели и завершение победы; не все варианты побега, смерти и боёв. Навык №28 требует 6 MP, проверенное состояние двух участников и точные нативные маркеры.
- Обязательная проверка роли, версии и SHA-256 всех установленных модулей до запуска. Старые или неполные копии требуют штатного обновления. Пинг примерно каждые 2 секунды, отсутствие pong 10 секунд, сервер ждёт кадр до 20 секунд; это обнаружение разрыва, не автоматический повтор боя.
- Автосохранение хост включает явно; максимум 24 попытки за запуск, не чаще 300 секунд, 4 секунды непрерывной готовности обоих клиентов при свежести 0,9 секунды. Сервер повторно проверяет известные блокировки, состояние сумок/персонажей, соединение перед фиксацией. Нет мгновенной распределённой блокировки. В режиме opt-in ручная F5 тоже требует готовности. Доказаны реальная фиксация новой точки, отказ при событии/движении/отключении, загрузка с исходной позицией хоста и отдельными сумками, отказ повреждённой копии до Marshal. Обычные сейвы не затрагиваются.

- v0.43: проба роли при подключении привязывает нативный хост к слоту 1, гостя к слоту 2; неверная роль или токен не должны занимать чужой слот. Сохранённые координаты удерживаются для уже открытой транзакции, но новые действия, требующие близости, следование F8, сигналы и отображение ждут нового принятого сообщения позиции. Смена карты очищает противоречивый HUD. Контролируемый нативный повтор соединения с тем же игровым процессом проверен; автоматический перезапуск незавершённого боя не обещается.
- Снимок сервера клиенту допускается до 8192 байт, обычные команды — прежние 4096, ограниченные инвентарные кадры — 65536. Направление расширения проверяется; клиентский снимок не получает больший лимит. Проверен реальный localhost обмен с длинными UTF-8 именами и экранированным текстом.
- Сравнение двух коротких кодов проверяет по локальным публичным исходникам пакет и совместимость сеанса; это ручная диагностика, не аутентификация и не подтверждение связи.
- Необязательный локальный монитор запускается через пустой маркер до старта игры; экспортирует только ограниченные счётчики обновлений, не сохраняет личные данные и не управляет окнами/игровым движком.
- Map1/e6 p2: строгий исходный маршрут NPC e8 выполняется только хостом, 10 шагов и одно изменение s27; гость получает общее состояние сцены без воспроизведения маршрута, личных предметов или перемещения. В v0.44 схема оставалась из 89 ключей. Навык №30: нативный эффект по всем живым целям и 12 MP, точный токен всех целей, проверка навыка/маркера/актора/целей перед исполнением. 

- v0.44: отряд 68 карты 37/e8 (один противник №41) разрешён только с проверенной оригинальной страницей отряда без действий и точным набором действий противника. Навык №9 использует оригинальные требования, гарантированное попадание, 0 MP/TP и нативный выбор всех живых целей; подтверждена победа в двух клиентах на одном ПК, по 300 душ каждому. В v0.44 отряды 69/70 и новые боссы не расширялись.
- v0.45: Map51/e95 p3 сохраняет исходную объединённую ChoiceEX форму из шести вариантов (один выбор). Хост подтверждает, оба получают одну одинаковую награду; p4 только повторяет исходный текст. Требуются проверенные страницы, живая связь, близость гостя, точные ревизии сумок и готовность прогресса. При обрыве связи до подтверждения выдача блокируется. Общий ключ ss.51.95.A расширяет схему до 90 ключей; при загрузке проверенного прежнего 89-ключевого кооп-сохранения флаг берётся из исходного состояния хозяина без повторной выдачи. Доказаны обе группы выбора, F5 и восстановление с заново запущенным гостем. Устойчивость к произвольному аварийному завершению между независимыми сетевыми обновлениями не гарантируется.
- v0.45: отдельное ручное F5 без гостя доступно только при выключенном автосохранении, ранее подтверждённом состоянии гостя, безопасной карте и отсутствии блокирующих операций; сервер повторно проверяет сохранённые сумку/персонажа гостя и согласованный мир. Нативно проверено повторное подключение в тот же работающий сеанс. Это не обещание автономной синхронизации всего сюжета или восстановления незавершённой битвы.
- v0.45: добавлены точные отряды 65 (враг 40, один экземпляр) и 69 (враг 41, два экземпляра) на Map37/e8; проверены нативные победы и расчёт отдельных наград. На тот момент всего семь проверенных встреч.
- v0.47: точный Map37/e8/70 имеет три экземпляра врага #41 с отдельными индексами 0/1/2. Нативный бой на двух клиентах одного ПК подтвердил оригинальный навык #9 у обоих игроков (без расходов MP/TP), выбор всех живых целей и исключение погибших индексов 0/1 при атаке на оставшегося врага. После нативной победы каждый получил 900 душ; D-флаг зафиксирован однократно, подтверждения обоих участников получены. Всего восемь проверенных встреч. Непроверенные события и группы не разрешены.
- В Windows запуск и установщик используют проверку точного пути уже открытого Game.exe и общий именованный мьютекс на копию. Сетевые/перенаправленные пути отклоняются до обхода; при остановке моста процесс игры не завершается. Запись Python IPC использует уникальные временные файлы с эксклюзивным созданием и атомарной заменой; прежний предсказуемый временный файл больше не перезаписывается. Проверено на синтетической жёсткой ссылке и локальном обмене IPC.

Подключение с двух физических ПК, полное прохождение всех квестов и стабильность длинного прохождения пока не подтверждены. Не используй ценные обычные сохранения. У обоих игроков должна быть одинаковая версия мода: сетевой протокол v2 несовместим с предыдущими версиями.

### Установка (для опытных тестировщиков)
1. Каждому игроку нужна своя законно приобретённая копия игры. Работай с **отдельной резервной копией**, а не оригиналом. В проект не входят файлы игры, сохранения, исполняемые файлы или сам загрузчик модов.
2. Установи [Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader) v1.0.0 из репозитория автора. Сначала закрой игру. Сейчас поддерживается только точная проверенная сборка. Проверка отклонит несовместимый архив; не обходи её.
3. Если проверенный загрузчик оказался после Main, запусти скрипт `scripts/Repair-LoaderOrder.ps1` в PowerShell на своей тестовой копии: сначала без `-Apply` (проверка без изменений), затем с `-Apply` только после успешной проверки. Скрипт отклоняет несовместимые хэши и сохраняет резервную копию. Если порядок уже исправлен, ничего не изменится.
4. Для разработки использован Python 3.14; сетевой код работает со стандартной библиотекой Python. Закрой игру и выполни в папке распакованного мода:

```powershell
python install_mods.py host --game "D:\Games\BS2-host" --confirmed-closed
# На ПК второго игрока — гостевая копия:
python install_mods.py guest --game "D:\Games\BS2-guest" --confirmed-closed
```

Установщик меняет только скрипты этого мода. Он не перезаписывает непроверенные существующие кооп-моды и не трогает обычные сохранения. Для обновления своей установленной роли используй `--update`; изменённые вручную скрипты не будут перезаписаны без предупреждения.

### Запуск
Примеры рассчитаны на приватный VPN или доверенную локальную сеть, **не на открытый порт в Интернете**. Оба игрока вводят одинаковый пароль сессии (минимум 12 символов). Сетевой протокол не шифрует трафик самостоятельно: для удалённой игры используй защищённый приватный VPN и не открывай порт публично. Подставь свои пути и частный IP хоста. Мод не меняет правила брандмауэра.

Хост:
```powershell
python network/portable_session.py host --game "D:\Games\BS2-host" --work "D:\BS2-Coop-host" --address 192.168.1.50 --trusted-private-network
```
Гость:
```powershell
python network/portable_session.py guest --game "D:\Games\BS2-guest" --work "D:\BS2-Coop-guest" --address 192.168.1.50 --trusted-private-network
```

Для экспериментального режима оба игрока добавляют `--reverse-alpha` к своим командам или включают «Экспериментальный бой гостя (включить у обоих)» в графическом запускаторе. Обычный режим — без этого параметра, он выключен по умолчанию; несовпадающие режимы отклоняются при подключении.

Нажми «ОК» в диагностическом окне загрузчика. Начинай с совместимых тестовых сохранений или новой игры. Гость: пройди всё оригинальное вступление и самостоятельно выбери класс; общий прогресс доступен только на безопасной карте после его завершения. На Map1 нажми F9; на последующих безопасных картах общий прогресс может включиться автоматически. F8 по умолчанию выключен и включает/выключает следование, индикатор ON/OFF справа сверху. Хост: F5 — создать отдельное кооперативное сохранение; выбери его в меню запускатора с подтверждением либо явно укажи `--resume-checkpoint <generation>`. Гость: `--reconnect` — попытаться переподключиться к ещё работающему хосту. Не отправляй и не публикуй пароль или файлы токенов. Не смешивай моды хоста и гостя в одной копии игры.

SHA-256 проверенного оригинального архива: `7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b`; после установки загрузчика и исправления порядка: `cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182`. Эти хэши служат для проверки совместимости, а не для получения самой игры.

### Разработка и сообщения об ошибках
Для автоматических тестов добавь каталог `network` в PYTHONPATH и запусти `python -m unittest discover -s network/tests`. В сообщении об ошибке укажи версию мода, роль, карту, шаги для воспроизведения и очищенные логи. Не прикладывай файлы игры, личные данные и токены. Среди известных ограничений — неполная синхронизация сюжета, незавершённый интерфейс и пока только локальные интеграционные тесты. Это фанатский проект, не связанный с разработчиками игры и автором загрузчика. Права на игру принадлежат соответствующим правообладателям; оригинальная игра и загрузчик являются отдельными зависимостями.

---

## English

Unofficial experimental two-player cooperative mod for Black Souls II (Windows / RGSS3). **Developer preview, not a finished campaign or a supported public multiplayer service.**

[Changes](CHANGELOG.md#english) · [Security](SECURITY.md#english)

### What works in the tested build
- v0.46: original introduction maps 185/7/110/97/98/99 remain entirely personal. Activation requires the original s102, v6 and selected actor, plus a first safe native map frame after the original interpreter completes (including Map99/e2 after its transfer to Map1). Readiness is runtime-only and bound to the current native party, not a new persistent flag. The guest character is accepted before its bag; a mismatched character cannot import the previous bag or progress. F8 is off by default and cannot transfer into introduction maps. Manual F9 remains available on Map1. Two actual clients on one PC verified the original actor3/class2 and actor9/class8 classes, different native starting rewards and independent movement. A separate disposable native ordinary-save reload and rejoin to the same session were verified: the save file stayed unchanged, the selected class and bag were preserved, and no second initial seed occurred. This verifies the specific native case, not every older save.
- Two local real game clients, shared map movement and native combat interface; the guest controls a separate character.
- Shared reviewed story flags and events, native dialogues and mirrored choices; the host confirms story decisions. Added the reviewed map 51 chain (events 95/96/97, flags 108/109); later unreviewed pages remain host-only. Rapid confirmations are tied to their native choice window. Existing checkpoints are supported.
- In the next reviewed story scene, both players see the original choice window and the host confirms. Both options unlock the next stage for both players without changing personal variables, inventories or positions.
- Eight reviewed dialogue events on map 53 mirror the host's text branch to the guest without changing either player's personal flags.
- Four stages of another story event and a shared one-time reward: either player can interact, both receive the items, and inventories remain separate. Capacity and rollback verified.
- Added another original NPC introductory dialogue on map 37; the host's temporary presentation effects remain local.
- Independent random battle loot; separate inventory, gear and souls; equal base battle rewards.
- 40 reviewed one-time map pickups: one player interacts, both receive the fixed reward and the object is consumed, including on separate maps. Original page and coordinates are validated; pickups during battle are not supported.
- Separate co-op checkpoints and reconnect support. Tested with all 1,150 item/weapon/armor IDs in the installed game.

- Experimental independent battles across maps and on the same map (either player starts first, more than five tiles apart): 32 reviewed battle events, including 20 randomized encounters and one special empty troop, real game engines, exclusive guest character/inventory handoff. The host applies the result after its own battle; guest defeat runs the original local death and respawn sequence, including loss of souls, with a safe 1 HP fallback on script errors or unsupported character changes. In normal mode joining a guest-owned native battle is not supported.
- In a shared fight a defeated player stays in the native spectator interface; stale commands are rejected and original Raise restores control (Raise II uses native targeting but has not been separately engine-tested). On partner victory without revival, local native death runs; the guest has an exclusive transactional state handoff respecting native item recovery and dual acknowledgement. Cancellation before commit and successful Raise without penalty were tested. On whole-party defeat in a reviewed native encounter, the host follows the original defeat branch and the guest state is isolated until separate native recovery settles. Unreviewed custom defeat scripts are not expanded.

- New reverse battle: explicit opt-in experimental mode, off by default, requiring the same release and setting on both clients. The guest's native engine owns the guest-started fight; the host joins at a safe boundary within five tiles. Limited to map 51 events 13/14, troop 1; map 37 event 8, troops 65/66/67/68/69/70 and attack/guard, skills #9/14/15/25/28/30/33/34, and item #1. This does not cover every encounter, enemy group or skill. Guest-started shared victory, normal independent guest victory and individual escape were verified. An unfinished operation or connection loss can hold state; automatic continuation is not guaranteed.
- F5 is rejected during active reverse battles: a separate co-op checkpoint is allowed after settlement and synchronization. Post-battle checkpoint commit was verified; a controlled native restart test restored both separate inventories and character states exactly, without duplicate rewards.

- New in v0.41: separate read-only diagnostics in the launcher. Archive and required role/mode modules are checked; installer metadata and actual script hashes are checked against the package when verifiable metadata exists. Missing/unknown metadata does not prove an installed version. On explicit guest request, one bounded TCP connection to the chosen private numeric host IP/port is opened and closed without sending data: no hello, password, token or gameplay slot. This tests TCP, not game login. Diagnostics use fixed messages; known actual login errors are translated without forwarding arbitrary server responses. No firewall changes, discovery or scanning; the report contains no addresses, passwords or tokens.
- The host checkpoint picker reads the separate co-op repository and lists only verified generations with date, map and X/Y; exact manual ID entry remains available. A selected generation is revalidated before start: metadata, TSV and engine save must agree. Native load checks size and SHA-256 of the bytes before Marshal. Controlled native tests verified exact two-client restoration and rejection of damaged, missing and wrong-size files. This is integrity verification, not authenticity; use only your own trusted saves. The guest’s old position is not persisted.

- v0.42: partner HUD and map signals are display-only; transmitted map coordinates and HP/MP are numeric. Location labels come from local map data, with numeric fallback. Signal TTL, disconnect and ordinary F6 routing were tested.
- v0.42 Map1/e6 p0/p1/p3 validators and native p3 dialogue synchronization preserve personal items and transfers; private/stale branches blocked. Map37/e8 supports exact troops 66/67, living native target indices and true victory settlement; not general escape, death or battle coverage. Skill #28 requires 6 MP and exact reviewed native idle markers.
- Require exact installed role, version and all shipped module SHA-256 before launch; old or incomplete copies need official update. Ping about every 2s, missing pong 10s, server frame deadline 20s; liveness detection, not automatic battle replay.
- Host opts into autosave: at most 24 attempts per launch, 300s interval, stable idle 4s and freshness 0.9s for both clients. Server rechecks known locks, bag/character and connection state before commit. No instantaneous distributed freeze. Manual F5 under opt-in also requires idle evidence. Native commit, event/movement/disconnect deferral, exact host position and separate bag restoration, damaged-copy rejection before Marshal verified. Ordinary saves untouched.

- v0.43: role admission binds the native host to slot 1 and guest to slot 2; wrong roles/tokens cannot occupy the other slot. Retain prior coordinates for already bound settlement, but wait for a newly accepted position for new proximity actions, F8 following, map signals and rendering. Map transitions clear contradictory cached HUD. Controlled same-process native reconnect verified; automatic recovery of unfinished battles is not promised.
- Server-to-client snapshots have a separate 8192-byte cap. Ordinary commands retain 4096 and bounded inventory frames 65536. The wider snapshot budget is directional, not available to client-sent snapshots. Live localhost tests cover long UTF-8 names and escaped strings.
- Short package/session comparison codes are derived from locally verified public code/compatibility; manual comparison only, not authentication or proof of connectivity.
- Optional local monitor is enabled by an empty marker before game boot; emits only bounded update counters, stores no personal data and never controls windows or the engine.
- Map1/e6 p2: exact original NPC e8 route runs only on the host (10 steps, one s27 write); guest receives shared scene state without replaying the route, personal items or transfer. The v0.44 schema retained 89 keys. Skill #30: native all-living-enemy effect, 12 MP, exact all-target token, skill/marker/actor/target validation before execution.

- v0.44: map 37/e8 troop 68 (one enemy #41) is admitted only with the verified original no-op troop page and exact enemy action list. Skill #9 retains original requirements, certain-hit, 0 MP/TP and native all-living-target selection; victory verified in two clients on one PC, 300 souls per player. v0.44 did not expand troops 69/70 or new bosses.
- v0.45: Map51/e95 p3 preserves the original merged six-option ChoiceEX (one choice). The host confirms, both receive one identical reward; p4 mirrors the original reminder only. Exact pages, a nearby online guest, matching bag revisions and healthy progress synchronization are required. Disconnect before confirmation blocks the grant. Shared key ss.51.95.A expands the schema to 90 keys; a verified legacy 89-key checkpoint uses the native host flag without retroactive rewards. Both choice groups, F5 and restoration with a freshly launched guest were native-tested. Arbitrary crashes between independent network updates are not guaranteed safe.
- v0.45: manual F5 without the guest is allowed only with autosave off, previously confirmed guest state, a safe map state and no blocking operation; the server rechecks the retained guest bag/character and converged world. Rejoining the same running session was native-tested. This does not promise autonomous synchronization of the entire campaign or recovery of an unfinished fight.
- v0.45: adds exact Map37/e8 troops 65 (one enemy #40) and 69 (two enemies #41); native victories and separate reward settlement verified. Seven reviewed encounters at that release.
- v0.47: exact Map37/e8/70 has three instances of enemy #41 with distinct indices 0/1/2. Native battle on two clients on one PC verified original skill #9 for both players (no MP/TP cost), all living targets and exclusion of naturally dead indices 0/1 when attacking the remaining enemy. Native victory granted 900 souls to each; the D flag committed once and both acknowledgments were received. Eight reviewed encounters total. Unreviewed events and groups remain excluded.
- On Windows, launch and installation check the exact path of an already running Game.exe and share a per-copy named mutex. Network/reparse paths are rejected before traversal; bridge failure does not terminate the game. Python IPC uses exclusively created unique temporary files and atomic replacement, so a preexisting predictable temporary filename is no longer overwritten. Verified with a synthetic hardlink and local IPC exchange.

A separate physical-PC multiplayer session, complete story/quest coverage and long-campaign stability are not verified. Do not use a valuable ordinary save. Both players must use the same release; protocol v2 is incompatible with older versions.

### Installation (advanced testers only)
1. Each player needs their own legitimately acquired game copy. Work on a **separate backup copy**, not the original. This project contains no game assets, saves, executable, or loader binary.
2. Install [Black Souls II Mod Loader](https://github.com/dazashu/Black-Souls-II-Mod-Loader) v1.0.0 from its author's repository. Close the game first. Only the exact tested original archive is currently supported. The preflight rejects other builds; do not bypass it.
3. If the tested loader inserts after Main, run `scripts/Repair-LoaderOrder.ps1` on your game copy from PowerShell, first without `-Apply` (dry run), then with `-Apply` only if verified. The script refuses unsupported hashes and retains the backup. If the archive is already correctly patched, it reports that and changes nothing.
4. Python 3.14 was used for development; the networking modules use Python's standard library. Run from the extracted mod folder with the game closed:

```powershell
python install_mods.py host --game "D:\Games\BS2-host" --confirmed-closed
# On player 2's PC, choose a guest copy instead:
python install_mods.py guest --game "D:\Games\BS2-guest" --confirmed-closed
```

The installer modifies only this project's mod scripts. It refuses to overwrite existing unmanaged co-op modules and does not modify ordinary saves. For a future matching-role release use `--update`; modified scripts are never silently overwritten.

### Launch
The examples use a private VPN or trusted LAN, **not Internet port forwarding**. Each player supplies the same session password (at least 12 characters). The protocol is not encrypted; use an encrypted private VPN for remote play and never expose the port publicly. Substitute your actual private host address and paths. No firewall rules are changed by the mod.

Host:
```powershell
python network/portable_session.py host --game "D:\Games\BS2-host" --work "D:\BS2-Coop-host" --address 192.168.1.50 --trusted-private-network
```
Guest:
```powershell
python network/portable_session.py guest --game "D:\Games\BS2-guest" --work "D:\BS2-Coop-guest" --address 192.168.1.50 --trusted-private-network
```

For the experimental mode, BOTH players append `--reverse-alpha` to their commands or enable “Experimental guest-start battle (both players)” in the graphical launcher. Normal mode omits the option; it is off by default. Connections with mismatched modes are rejected.

Click the loader diagnostic OK when shown. Begin from compatible test saves or new games. Guest: independently complete the full original introduction and choose a class; shared state is available only on a safe map after it finishes. Press F9 on Map1; on later safe maps shared state may activate automatically. F8 is off by default and toggles optional host following, with an ON/OFF indicator. Host: F5 writes a separate cooperative checkpoint; choose it in the launcher and confirm, or explicitly pass `--resume-checkpoint <generation>`. Guest: `--reconnect` attempts to reconnect to a still-running host session. Never send or post your password or token files. Do not mix host and guest mods in a single copy.

The tested original archive SHA-256 is `7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b`; after the approved loader/order correction it is `cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182`. These fingerprints distinguish the compatible build, not a source for obtaining the game.

### Development / bug reports
Run `python -m unittest discover -s network/tests` with `network` on PYTHONPATH. Report mod version, role, map, reproducible steps and sanitized logs; no game files, personal data or tokens. Known limitations include untranslated UI, incomplete campaign events and local-only integrated tests. This is a fan-made project, not affiliated with the game developer or mod loader author. All game rights remain with their respective owners; the original game and loader are separate dependencies.
