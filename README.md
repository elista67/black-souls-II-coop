# Black Souls II Co-op

**Мод бесплатный.** Буду рад любой поддержке развития проекта: [Boosty elista](https://boosty.to/elista). Новости и обновления также публикуются там.

**The mod is free.** Voluntary support and development updates: [Boosty elista](https://boosty.to/elista).

**v0.41-alpha** · [Русский](#русский) · [English](#english)

## Русский

### Что это за мод?

Black Souls II Co-op — неофициальный мод, который позволяет двум игрокам проходить Black Souls II вместе. Первый игрок создаёт игру (хост), второй к нему подключается (гость).

**Мод ещё разрабатывается.** Сейчас доступна тестовая альфа-версия, а не готовая полная игра.

### Что уже можно делать

- Ходить по разным картам или вместе сражаться с противниками. F8 включает следование за хостом по желанию; метка справа сверху показывает ON/OFF.
- Начинать бой одному, если второй игрок дальше 5 клеток. Подойти к метке BATTLE и вступить посреди боя. Побег каждого игрока отдельный. У гостя отображается обычная анимация входа в бой.
- Играть за отдельных персонажей, использовать свои предметы, экипировку и души.
- Получать случайный лут с врагов отдельно. 40 проверенных находок на карте получает каждый, даже если их поднял только один игрок на другой локации (вне боя).
- Вместе видеть диалоги и варианты ответов. Решение принимает хост; быстрые последовательные выборы синхронизируются по порядку.
- Сохранять общий прогресс отдельно от обычных сохранений. **Новое в v0.41:** хост может выбрать проверенный кооп-сейв из списка с датой, картой и координатами; ручной ввод имени остался.
- Проверять подключение в запускаторе: локальные файлы и по желанию один указанный частный адрес хоста. Ответ TCP-порта ещё не означает, что вход в игру успешен.
- **Новый экспериментальный режим:** хост может вступить в уже начатый гостем бой на карте 51 (события 13 и 14). Включается отдельно у обоих игроков; по умолчанию выключен.

- В следующей проверенной сюжетной сцене оба игрока видят родное окно выбора, решение подтверждает хост. Оба варианта открывают следующий этап для обоих; личные переменные, предметы и перемещения остаются раздельными.
- Восемь проверенных событий диалогов на карте 53 показывают гостю выбранную хостом ветку текста; личные флаги игроков не меняются.
- Четыре этапа ещё одного сюжетного события и общая одноразовая награда: любой игрок может выполнить действие, оба получают предметы, личные инвентари раздельные. Проверены переполнение и откат.
- Добавлена ещё одна вступительная сцена NPC на карте 37; её временные эффекты остаются локальными у хоста.
### Скачать

- [Кооперативный мод](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.41-alpha.zip)
- [Загрузчик модов 1.0.0 (BlackSoulsModLoader.exe)](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0)

### Как начать играть?

1. [Скачай мод](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.41-alpha.zip) и распакуй его.
2. У каждого игрока должна быть своя копия игры. Сделай резервную копию и установи [загрузчик модов 1.0.0](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0).
3. Запусти `Start-Coop.cmd`, выбери роль (хост или гость), укажи папку игры и установи мод.
4. В том же запускаторе выбери «Запустить». Хост начинает игру, гость подключается по локальной сети или защищённой VPN. Для экспериментального боя гостя оба игрока включают соответствующий пункт в запускаторе. Хост при запуске выбирает новый сеанс или нужный кооп-сейв.
5. Если не получается подключиться, выбери пункт `3 — Диагностика` в консоли или «Диагностика подключения» в графическом запускаторе. Сетевая проверка необязательна, пароль для неё не нужен.

[**Подробная инструкция по установке и запуску, шаг за шагом →**](INSTALL.md#русский)

### Насколько мод готов?

Автоматические тесты ядра: 323 пройдены, 1 пропущен (всего 324), без ошибок; Windows не разрешила создание символической ссылки для одного теста. Проверены два клиента игры на одном ПК. Ещё предстоит проверить игру с двух отдельных ПК, доработать оставшиеся квесты и проверить полное прохождение. На карте 51 добавлены два последовательных этапа одной сюжетной цепочки. На разных картах можно вести отдельные бои (пока 32 проверенных боевых события гостя). На одной карте оба игрока могут начать разные бои в любом порядке, находясь дальше пяти клеток друг от друга. В отдельном бою гостя теперь работает обычная игровая гибель с потерей душ и возрождением; при ошибке сценария предусмотрен безопасный возврат. В совместном бою погибший игрок наблюдает до конца сражения; Штатный Raise возвращает его в бой. Если напарник победил, но не воскресил погибшего, тот возрождается у костра с потерей душ. Проверено также продолжение боя при свёрнутом окне обоих игроков. При общей гибели в проверенных боевых событиях оба игрока возрождаются отдельно с потерей своих душ. В новом экспериментальном режиме подтверждены победа в совместном бою, начатом гостем, и раздельный побег; проверена также победа гостя в обычном отдельном бою. Пока в экспериментальном режиме доступны лишь две проверенные встречи, атака/защита, навыки №14/15/25/33/34 и предмет №1. F5 во время обратного боя отклоняется; отдельное сохранение после его завершения подтверждено, в контролируемом нативном тесте после перезапуска точно восстановлены раздельные сумки и состояние персонажей хоста и гостя без повторной выдачи награды. В v0.41 также проверен нативный перезапуск из выбранного сохранения с точным состоянием обоих игроков. Повреждённые, отсутствующие или неверные по размеру файлы контрольной точки отклоняются. Автосохранение ещё не добавлено. Автоматическое восстановление незавершённого экспериментального боя после обрыва связи не подтверждено. Используй тестовые сохранения и не открывай игровой порт в Интернет.

[Что нового в версиях](CHANGELOG.md#русский) · [Технические детали](TECHNICAL.md#русский)

---

## English

### What is this mod?

Black Souls II Co-op is an unofficial mod that lets two players play Black Souls II together. The first player hosts the game, and the second joins as a guest.

**Work in progress.** This is an experimental alpha, not a fully playable release.

### What's working

- Explore separate maps or fight enemies together. F8 toggles optional host following; the upper-right indicator shows ON/OFF.
- Start a battle alone when the other player is more than 5 tiles away. Approach the BATTLE marker to join an ongoing fight. Each player can escape separately. The guest sees the original battle transition.
- Play separate characters, with your own items, equipment and souls.
- Get independent random enemy loot. Both players receive the 40 reviewed fixed map pickups, even on different maps (outside combat).
- See the same dialogue and choices. The host confirms decisions; rapid consecutive choices are synchronized in order.
- Save shared co-op progress separately from ordinary saves. **New in v0.41:** the host can select a verified checkpoint by date, map and coordinates; manual checkpoint ID entry remains available.
- Check connection problems from the launcher: local files and, optionally, one selected private host address. An open TCP port does not prove a successful game login.
- **New experimental mode:** the host can join a battle already started by the guest on map 51 (events 13 and 14). Both players must opt in; it is off by default.

- In the next reviewed story scene, both players see the original choice window and the host confirms. Both options unlock the next stage for both players without changing personal variables, inventories or positions.
- Eight reviewed dialogue events on map 53 mirror the host's text branch to the guest without changing either player's personal flags.
- Four stages of another story event and a shared one-time reward: either player can interact, both receive the items, and inventories remain separate. Capacity and rollback verified.
- Added another original NPC introductory dialogue on map 37; the host's temporary presentation effects remain local.

### Downloads

- [Co-op mod](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.41-alpha.zip)
- [Mod loader 1.0.0 (BlackSoulsModLoader.exe)](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0)

### How to start

1. [Download the mod](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.41-alpha.zip) and extract it.
2. Each player needs their own copy of the game. Back it up and install the [mod loader 1.0.0](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0).
3. Double-click `Start-Coop.cmd`, select host or guest, choose your game folder and install.
4. Choose Start in the same launcher. The host starts the game, then the guest joins via a local network or secure private VPN. To try guest-started battles, both players enable the corresponding experimental option. The host chooses a new session or an existing checkpoint.
5. If you have connection problems, choose console action `3 — Diagnostics` or the Connection diagnostics button in the graphical launcher. The optional network test does not need your password.

[**Step-by-step installation and play guide →**](INSTALL.md#english)

### How ready is it?

Core automated tests: 323 passed, 1 skipped (324 total), no failures/errors; Windows symlink creation permission was unavailable for one test. Two real game clients have been tested on one PC. Two separate PCs, the remaining quests, and a full campaign playthrough still need testing. Two consecutive stages of a story chain on map 51 are now synchronized. Independent battles are experimental (32 reviewed guest battle events). On the same map, separated players can start different fights in either order (more than five tiles apart). The guest now runs the original defeat and respawn sequence in an independent battle, including loss of souls, with a safe fallback on script errors. During a shared fight, a dead player spectates while the living partner fights. Native Raise can revive them. If the partner wins without reviving them, the dead player respawns at their bonfire and loses souls. Both clients were tested continuing the fight while minimized. When both players are defeated in a reviewed encounter, each respawns separately and loses their own souls. The new opt-in mode has verified victory in a guest-started shared fight and individual escape; victory in a normal independent guest fight was also verified. The experimental mode remains limited to two reviewed encounters, attack/guard, selected skills #14/15/25/33/34 and item #1. F5 is rejected during a reverse battle; committing a separate checkpoint after settlement has been verified, and a controlled native restart test restored both separate inventories and character states exactly, without duplicate rewards. v0.41 also verified a native restart from a selected checkpoint with both players restored exactly. Damaged, missing or wrong-size checkpoint files are rejected. Autosave has not been added. Automatic recovery of an unfinished experimental battle after connection loss is not verified. Use disposable saves and do not expose the game port to the Internet.

[Version history](CHANGELOG.md#english) · [Technical details](TECHNICAL.md#english)
