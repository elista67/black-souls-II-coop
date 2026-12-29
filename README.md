# Black Souls II Co-op

**Мод бесплатный.** Буду рад любой поддержке развития проекта: [Boosty elista](https://boosty.to/elista). Новости и обновления также публикуются там.

**The mod is free.** Voluntary support and development updates: [Boosty elista](https://boosty.to/elista).

**v0.39-alpha** · [Русский](#русский) · [English](#english)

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
- Сохранять общий прогресс отдельно от обычных сохранений.

- В следующей проверенной сюжетной сцене оба игрока видят родное окно выбора, решение подтверждает хост. Оба варианта открывают следующий этап для обоих; личные переменные, предметы и перемещения остаются раздельными.
- Восемь проверенных событий диалогов на карте 53 показывают гостю выбранную хостом ветку текста; личные флаги игроков не меняются.
- Четыре этапа ещё одного сюжетного события и общая одноразовая награда: любой игрок может выполнить действие, оба получают предметы, личные инвентари раздельные. Проверены переполнение и откат.
- Добавлена ещё одна вступительная сцена NPC на карте 37; её временные эффекты остаются локальными у хоста.
### Скачать

- [Кооперативный мод](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.39-alpha.zip)
- [Загрузчик модов 1.0.0 (BlackSoulsModLoader.exe)](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0)

### Как начать играть?

1. [Скачай мод](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.39-alpha.zip) и распакуй его.
2. У каждого игрока должна быть своя копия игры. Сделай резервную копию и установи [загрузчик модов 1.0.0](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0).
3. Запусти `Start-Coop.cmd`, выбери роль (хост или гость), укажи папку игры и установи мод.
4. В том же запускаторе выбери «Запустить». Хост начинает игру, гость подключается по локальной сети или защищённой VPN.

[**Подробная инструкция по установке и запуску, шаг за шагом →**](INSTALL.md#русский)

### Насколько мод готов?

Уже пройдено 178 автоматических тестов. Проверены два клиента игры на одном ПК. Ещё предстоит проверить игру с двух отдельных ПК, доработать оставшиеся квесты и проверить полное прохождение. На карте 51 добавлены два последовательных этапа одной сюжетной цепочки. На разных картах можно вести отдельные бои (пока 32 проверенных боевых события гостя). На одной карте оба игрока могут начать разные бои в любом порядке, находясь дальше пяти клеток друг от друга. В отдельном бою гостя теперь работает обычная игровая гибель с потерей душ и возрождением; при ошибке сценария предусмотрен безопасный возврат. В совместном бою погибший игрок наблюдает до конца сражения; Штатный Raise возвращает его в бой. Если напарник победил, но не воскресил погибшего, тот возрождается у костра с потерей душ. Проверено также продолжение боя при свёрнутом окне обоих игроков. При общей гибели в проверенных боевых событиях оба игрока возрождаются отдельно с потерей своих душ. Вступление хоста в самостоятельный бой гостя ещё в разработке. Используй тестовые сохранения и не открывай игровой порт в Интернет.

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
- Save shared co-op progress separately from ordinary saves.

- In the next reviewed story scene, both players see the original choice window and the host confirms. Both options unlock the next stage for both players without changing personal variables, inventories or positions.
- Eight reviewed dialogue events on map 53 mirror the host's text branch to the guest without changing either player's personal flags.
- Four stages of another story event and a shared one-time reward: either player can interact, both receive the items, and inventories remain separate. Capacity and rollback verified.
- Added another original NPC introductory dialogue on map 37; the host's temporary presentation effects remain local.

### Downloads

- [Co-op mod](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.39-alpha.zip)
- [Mod loader 1.0.0 (BlackSoulsModLoader.exe)](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0)

### How to start

1. [Download the mod](https://github.com/elista67/black-souls-II-coop/archive/refs/tags/v0.39-alpha.zip) and extract it.
2. Each player needs their own copy of the game. Back it up and install the [mod loader 1.0.0](https://github.com/dazashu/Black-Souls-II-Mod-Loader/releases/tag/1.0.0).
3. Double-click `Start-Coop.cmd`, select host or guest, choose your game folder and install.
4. Choose Start in the same launcher. The host starts the game, then the guest joins via a local network or secure private VPN.

[**Step-by-step installation and play guide →**](INSTALL.md#english)

### How ready is it?

178 automated tests have passed. Two real game clients have been tested on one PC. Two separate PCs, the remaining quests, and a full campaign playthrough still need testing. Two consecutive stages of a story chain on map 51 are now synchronized. Independent battles are experimental (32 reviewed guest battle events). On the same map, separated players can start different fights in either order (more than five tiles apart). The guest now runs the original defeat and respawn sequence in an independent battle, including loss of souls, with a safe fallback on script errors. During a shared fight, a dead player spectates while the living partner fights. Native Raise can revive them. If the partner wins without reviving them, the dead player respawns at their bonfire and loses souls. Both clients were tested continuing the fight while minimized. When both players are defeated in a reviewed encounter, each respawns separately and loses their own souls. Joining a guest-owned fight is still in development. Use disposable saves and do not expose the game port to the Internet.

[Version history](CHANGELOG.md#english) · [Technical details](TECHNICAL.md#english)
