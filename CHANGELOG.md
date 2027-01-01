# Список изменений / Changelog

[Русский](#русский) · [English](#english)

## Русский

### v0.55-alpha (экспериментальная альфа-версия)
- Добавлен экспериментальный исходный профиль полной игры 1.4. Обычная установка и запуск 1.4 пока намеренно заблокированы; прежняя поддерживаемая сборка остаётся доступной.
- В отдельном нативном тесте прошли выбор разных классов, личные исходные награды, подключение и независимое движение с F8 выключенным; финальное закрытие теста завершилось ошибкой. В ручной сессии пользователь наблюдал двух игроков онлайн на карте 1; оснастка завершилась ошибкой файла, полного теста нет.
- Уточнён допуск исходного локального перехода M51/e33 для экспериментального профиля; нативная проверка не выполнена.
- Дополнительное исправление отказа очереди гостевого ввода остаётся в частном тестировании и не входит в эту версию. Полная кампания, бои, обычный запуск 1.4 и Steam не квалифицированы.

### v0.53-alpha
- v0.53: третий проверенный костёр (карта 53, событие 13) открывается для обоих игроков. Гость рядом может запросить активацию; отдых у каждого остаётся отдельным, в оригинальном меню. Отдых напарника не меняет личные HP, предметы и точку возрождения. В двух игровых клиентах на одном ПК проверены совместная активация, отдельный отдых, новое F5-сохранение из 95 ключей и загрузка прежнего 93-ключевого кооп-сейва. Полная игра 1.4 пока не поддерживается.

### v0.52-alpha
- v0.52: гость в совместном бою видит значки состояний персонажей и оставшиеся ходы, включая бафы. Реальные тесты подтверждают защиту, усиление атаки и ослабление атаки врага в бою, начатом гостем. Счётчики уменьшаются, эффекты исчезают. Это только исправление отображения; расчёт боя остаётся у владельца битвы.
- Исправление проверено на прежней поддерживаемой сборке; совместимость полной игры 1.4 готовится отдельно. Отображение всех возможных эффектов и боёв пока не подтверждено.

### v0.51-alpha
- v0.51: второй проверенный костёр (карта 37, событие 18) открывается для обоих игроков. Гость рядом может запросить активацию; каждый отдыхает независимо в оригинальном меню. Проверены F5-сохранение из 93 ключей, его загрузка с гостем на другой карте и загрузка прежнего 91-ключевого кооп-сейва без повторных наград. Личные HP, предметы и точка возрождения при отдыхе другого игрока не меняются.
- Проверены четыре этапа на двух отдельных копиях игры на одном ПК; обычные сохранения не изменились. Поддержка остальных костров и всей кампании не подтверждена.

### v0.50-alpha
- Добавлена только проверенная встреча карты 53 (событие 15, отряд 8) в экспериментальном совместном бою гостя: один противник с 600 HP и 50 MP. Теперь девять конкретных встреч.
- Два настоящих клиента на одном ПК подтвердили оригинальные действия противника №7/60, вступление хоста с пяти клеток, навык №9 у обоих, нативную победу и отдельные 250 душ каждому без повторной выдачи. Обычные сейвы не изменены.
- Другие встречи отряда 8 и скрытная ветка этого боя не расширены. Экспериментальный режим по-прежнему выключен по умолчанию. Полное прохождение и игра с двух физических ПК не проверены.

### v0.49-alpha
- Добавлена совместная активация одного костра (карта 29, событие 15). Отдых каждого игрока остался оригинальным и индивидуальным. Нативно проверено отсутствие изменений личного состояния при активации, отдельный отдых обоих, создание F5-сохранения из 91 ключа, восстановление с новым гостем и совместимость проверенного прежнего кооп-сейва из 90 ключей. Все исходные контрольные сохранения сохранены без изменений.

### v0.48-alpha
- В обычном режиме совместного боя исправлена смена формы противника №5 ↔ №7 в двух исходных встречах: карта 51/событие 16 и карта 53/событие 19, отряд 4. Превращение выполняет оригинальная игра хоста, гость видит того же противника и исходный спрайт без повторного запуска боя.
- В обеих встречах проверены совместный старт и вступление гостя уже после превращения (реальный шаг с расстояния 6 до 5 клеток), обратное превращение, новый выбор действий и отклонение устаревших команд.
- Четыре нативных теста с двумя копиями игры на одном ПК завершились победой: каждый игрок получил 338 душ, награды не дублировались, обычные сохранения не изменились. Другие трансформирующиеся боссы, полное прохождение и игра с двух физических ПК не подтверждены.

### v0.47-alpha
- Добавлен отряд 70 на карте 37 (событие 8): три экземпляра врага №41. Теперь экспериментальный бой гостя поддерживает восемь проверенных встреч.
- В двух настоящих клиентах на одном ПК оба игрока применили оригинальный навык №9 по всем живым целям, включая действие гостя после гибели двух противников. Подтверждены победа и отдельная награда по 900 душ каждому без повторной выдачи. Обычные сейвы не изменены.
- Режим по-прежнему экспериментальный, выключен по умолчанию; полное прохождение и игра с двух физических ПК не проверены.

### v0.46-alpha
- Каждый игрок вводит имя, проходит родное вступление и выбирает свой класс самостоятельно. Отдельный выбор внешности не добавлен. Общий прогресс, сумка, персонаж и следование не активируются до конца оригинального вступления, в том числе последней сцены после перехода на Map1.
- Персонаж гостя синхронизируется прежде его сумки. Несовпадающий персонаж при повторном входе не импортирует прежнюю сумку и прогресс; F8 выключен по умолчанию, ручное F9 на первой спокойной карте сохранено.
- В реальной игре онлайн на двух клиентах одного ПК проверены выбор классов actor3/class2 и actor9/class8, родные раздельные стартовые награды, прохождение вступления через карты 97/98, первичная синхронизация и независимое перемещение. Отдельно проверены создание и нативная загрузка обычного сохранения в тестовой копии, повторное подключение к тому же сеансу, сохранение класса и сумки без повторной выдачи; файл сохранения не изменён. Все старые сохранения и игра с двух физических ПК не проверены.

### v0.45-alpha
- В v0.45 добавлены два проверенных отряда на карте 37 (событие 8): 65 и 69. Совместное вступление хоста в бой гостя теперь проверено для семи конкретных встреч. Отряд 70 остаётся отдельным боем гостя.
- На карте 51 (событие 95) оба игрока видят исходное меню из шести вариантов. Хост выбирает одну награду, которую получают оба ровно один раз. При потере связи до подтверждения выдача блокируется.
- Если гость отключился после синхронизации, хост может продолжить игру и нажать F5 в безопасном состоянии при выключенном автосохранении. Игра гостя должна быть подключена повторно к тому же работающему сеансу; незавершённый бой не восстанавливается автоматически.
- Проверены F5 после сюжетной награды, восстановление мира, позиции хоста и раздельных сумок/состояний персонажей с заново запущенным гостем, без повторной выдачи. Старое проверенное кооп-сохранение из 89 ключей также загружается; позиция гостя не сохраняется.
- Полное прохождение, новые классы, дополнительные игроки и игра с двух физических ПК не подтверждены.

### v0.44-alpha
- В v0.44 в экспериментальном бою гостя добавлены отряд 68 на карте 37 (событие 8) и навык №9: гарантированное попадание по всем живым противникам без расхода MP/TP. Проверена нативная победа, по 300 душ каждому.
- Запуск и обновление одной копии игры теперь блокируются, если эта копия уже открыта или занята другой операцией. При остановке сетевого моста игра не закрывается автоматически.
- Укреплена безопасная запись служебных файлов Python-моста: уникальные временные имена с эксклюзивным созданием, сохранение прежнего файла при ошибках записи. Проверено на синтетической жёсткой ссылке.
- Совместный бой остаётся экспериментальным и выключен по умолчанию. Отряды 69/70, полный сюжет и игра с двух физических ПК пока не подтверждены.

### v0.43-alpha
- Исправлены переходы между картами: старый спрайт и метки напарника исчезают с предыдущей локации, F8 и панель используют актуальные данные.
- Улучшено повторное подключение: гость не займёт место хоста; старые координаты не разрешают новые действия до подтверждения позиции. Проверен повтор связи с тем же игровым процессом в контролируемом тесте.
- В экспериментальном бою добавлен навык №30: расход 12 MP, действие по всем живым противникам. Два нативных сценария проверены.
- Продолжена синхронизация сюжета на первой карте: хост выполняет оригинальный маршрут NPC, у гостя обновляется состояние сцены без изменения личных предметов или перемещения.
- Диагностика показывает два коротких кода сеанса/пакета для ручного сравнения. Исправлен лимит сообщений состояния для длинных имён.
- Необязательная локальная проверка обновления игры выключена по умолчанию. Она показывает обновления карты/боя/графики и не управляет окнами.
- Исправлен откат установки новой версии при ошибке записи: созданные пустые папки мода не мешают повторному обновлению; существующие пользовательские файлы не удаляются.

### v0.42-alpha
- Новая панель напарника: здоровье (HP), мана (MP), название локации (или номер карты, если название недоступно), расстояние и состояние подключения. Устаревшие данные отмечаются отдельно.
- Быстрые сигналы на карте: Ctrl+F6 — «Сюда», Shift+F6 — «Опасность», Ctrl+Shift+F6 — «Жди». Метка видна напарнику на той же карте и исчезает сама. Обычная клавиша F6 работает как раньше.
- В экспериментальном режиме боя, начатого гостем, добавлена поддержка ещё одного навыка (№28). Проверены выбор живой цели и расход 6 MP. В тестовом бою награды остались раздельными: по 48 душ каждому.
- В экспериментальном режиме боя, начатого гостем, исправлены выбор цели и завершение двух проверенных боёв с несколькими противниками на карте 37. В реальных тестовых боях получено 600 и 900 душ соответственно.
- Улучшена синхронизация одного диалога на первой карте. Хост запускает оригинальный диалог, гость видит его в обычном игровом окне. Личные ветки, которые меняют предметы или перемещают игрока, не выполняются удалённо.
- Соединение теперь регулярно проверяется. Если оно пропало, мод больше не держит игрока бесконечно в состоянии «подключён». Повторное подключение выполняется существующим способом, не автоматически.
- Запуск проверяет, совпадает ли установленная версия мода и все необходимые файлы. Если игра не обновлена, закрой её, выбери «Установить / обновить» в запускаторе и попробуй снова. Обоим игрокам нужна одна версия мода.
- Экспериментальное автосохранение отдельного кооп-сейва: хост включает по желанию. Проверены создание и загрузка, блокировка при событии, движении гостя или разрыве связи. Обычные сейвы не перезаписываются. Позиция гостя до выхода не сохраняется.

### v0.41-alpha
- Диагностика подключения в запускаторе: read-only проверка архива игры, необходимых модулей для выбранной роли/режима, метаданных установщика и точных хэшей скриптов. Гость может явно запросить одну TCP-проверку выбранного частного числового IP и порта; без входа, пароля, токена и игрового слота. Ответ порта не доказывает вход в игру. Результат и сообщения известных отказов не выводят секреты или адреса в отчёт. Мод не сканирует сеть и не меняет брандмауэр.
- Хост может выбирать проверенный кооп-сейв с датой, картой и X/Y в запускаторе, подтверждая конкретное поколение; точный ручной ID сохранён. Связанные файлы .json/.tsv/.rvdata2 проверяются до запуска, а при нативной загрузке размер и SHA-256 проверяются до Marshal. В контролируемых нативных сценариях подтверждены точное восстановление у обоих клиентов и отказ для повреждённого, отсутствующего и неверного по размеру файла. Автосохранение пока не реализовано.
- Через настоящий запуск `Start-Coop.cmd` подтверждены диагностика, выбор конкретного кооп-сейва и отмена выбора.
- Автоматические тесты: 323 пройдены, 1 пропущен (всего 324), без ошибок; Windows не разрешила создание символической ссылки для одного теста. Полную кампанию, длительную сетевую сессию на двух физических ПК и остальные экспериментальные встречи ещё предстоит проверить.

### v0.40-alpha
- Экспериментальный бой, начатый гостем: хост может вступить в уже начатое гостем сражение в двух проверенных встречах карты 51 (события 13/14). Нативный движок гостя ведёт бой, раздельные сумки, души и случайный лут сохраняются. Режим выключен по умолчанию, включается отдельно у обоих игроков.
- Раздельный побег подтверждён в игре. Экспериментальный набор команд ограничен атакой/защитой, навыками №14/15/25/33/34 и предметом №1. Не все навыки, предметы и встречи поддерживаются.
- F5 во время активного обратного боя отклоняется; отдельный кооп-сейв после завершения боя зафиксирован. В контролируемом нативном тесте после перезапуска точно восстановлены раздельные сумки и состояние персонажей хоста и гостя без повторной выдачи награды. Автоматическое продолжение незавершённого боя после обрыва связи не подтверждено.
- Проверены победа в совместном бою, начатом гостем, и победа гостя в обычном отдельном бою. Успешно пройден 281 автоматический тест. Полное прохождение и подключение двух физических ПК не проверены.

### v0.39-alpha
- Карта 101, событие 16: четыре этапа общего сюжетного объекта, затем одноразовая награда обоим игрокам. Награду может забрать любой. При заполненной сумке или сбое выдачи прогресс не теряется, дубликаты невозможны; старые контрольные точки поддерживаются. Проверено для обоих игроков, без утверждений о сбросе маршрута NG+.
- Карта 37, событие 75: первая оригинальная реплика NPC теперь показывается гостю. Временный флаг презентации не синхронизируется, после реплики хост возвращается в исходное состояние.
- Три парных игровых сценария и 178 автоматических тестов.

### v0.38-alpha
- Добавлена синхронизация диалогов восьми проверенных событий карты 53. Ветку текста определяет игра хоста, гость видит её в штатном окне, которое закрывается вместе с хостом. Личные флаги игроков остаются раздельными.
- 4 сценария проверены в двух копиях игры (оба значения условия, повторная реплика, второе событие); 172 автоматических теста. Остальной сюжет ещё проверяется.

### v0.37-alpha
- Проверена сюжетная сцена на карте 101 (событие 15): оба варианта штатного выбора синхронизируют два сюжетных флага и открывают следующий этап обоим игрокам. Личные переменные, предметы и координаты не меняются; старые контрольные точки поддерживаются.
- Обе ветки проверены в двух запущенных копиях игры. 170 автоматических тестов. Остальной сюжет ещё проверяется.

### v0.36-alpha
- Синхронизированы два этапа сюжетной цепочки на карте 51: событие 95 и продолжение через 96 или 97. Оба игрока видят штатное окно выбора; решение принимает хост, затем NPC и сюжетные флаги обновляются у обоих. Раздельные инвентари сохраняются; непроверенные поздние страницы остаются только у хоста.
- Исправлена потеря подтверждений у двух одинаковых последовательных окон выбора при быстром нажатии. Решения передаются по порядку и привязаны к своему окну; гость не может подтвердить выбор отдельно. Старые кооп-сохранения совместимы.
- Оба варианта оригинального события и последовательные выборы проверены в движке. 167 автоматических тестов. Обратное вступление в бой гостя пока в разработке.

### v0.35-alpha
- При поражении обоих игроков в проверенном оригинальном боевом событии каждый независимо возрождается у своего костра и теряет собственные души. Хост выполняет родную ветку поражения ровно один раз, а гость отдельно проходит тот же сценарий без лечения его персонажа копией хоста.
- Проверено настоящее событие карты 51, включая отдельный инвентарь, отсутствие награды за поражение и безопасный откат гостя при отмене до подтверждения. Поддержка непроверенных особых сценариев гибели не расширена. 160 автоматических тестов.

### v0.34-alpha
- Погибший игрок остаётся в совместной битве наблюдателем, а живой продолжает сражение. Исправлено зависание ATB на ходе погибшего, обновление целей и отображение доступных навыков. Оригинальный Raise работает в обе стороны; после воскрешения игрок снова может атаковать.
- Если напарник победил без воскрешения, погибший возрождается у собственного костра с потерей душ. Состояние живого игрока и его награда сохраняются. Гостевое возрождение подтверждается обоими клиентами с проверкой штатного пополнения предметов и откатом при отмене. Успешный Raise не вызывает повторную смерть.
- Проверены реальные бои с непрерывно свёрнутым окном гостя и хоста, включая воскрешение, атаку и завершение синхронизации. 147 автоматических тестов. При гибели обоих оригинальное поражение работает, полный сценарий возрождения гостя ещё в разработке.

### v0.33-alpha
- На одной карте гость теперь может начать отдельный бой первым, если игроки находятся дальше пяти клеток. Хост может начать другой бой, но не с тем же противником.
- В реальном движке проверены оба порядка начала боя, защита от дубля и восстановление после отмены гибели гостя. 128 автоматических тестов. Вступление хоста в уже начатый бой гостя пока не поддерживается.

### v0.32-alpha
- Если бой отменён до подтверждения результата смерти, гость восстанавливает состояние до смерти. Проверено в игре с имитацией разрыва соединения на сервере.
- В отдельном бою гостя восстановлен оригинальный сценарий гибели: потеря душ и возрождение происходят в его собственной игре, не прерывая бой хоста.
- При ошибке оригинального сценария данные восстанавливаются, гость возвращается с 1 HP. Проверены обычная гибель, принудительная ошибка и регрессия победы.
- 122 автоматических теста. Вступление хоста в самостоятельный бой гостя ещё не поддерживается.

### v0.31-alpha
- Независимые бои расширены с 11 до всех 32 ранее проверенных боевых событий. 20 случайных встреч на карте 37 выбирают штатную группу врагов в зависимости от условий хоста, не перезаписывая сюжетные переменные и переключатели гостя.
- В реальном движке подтверждены победа в первой случайной группе, побег во второй и специальное событие карты 29, которое штатно сбрасывает скрытность и завершается без награды.
- Ограничения на вступление хоста в отдельный бой гостя и полноценный сценарий гибели пока сохраняются. 120 автоматических тестов.

### v0.30-alpha
- Когда хост уже сражается, гость может начать другой проверенный бой на той же карте дальше пяти клеток. На расстоянии до пяти сохраняется совместное вступление; один и тот же противник не запускается в двух боях, даже при различии координат у клиентов.
- Отдельная метка `GUEST BATTLE` у хоста показывает текущий бой гостя. Вступление хоста в локальный бой гостя и обратный порядок двух самостоятельных боев на одной карте ещё в разработке.
- В реальном движке подтверждены отдельные бои на одной карте, победа гостя, отклонение повторного боя с тем же противником и отображение метки. 118 автоматических тестов.

### v0.29-alpha
- Экспериментальные независимые бои на разных картах: гость запускает 11 проверенных обычных встреч в собственном игровом движке, хост может сражаться параллельно. Победа, побег, поражение и передача результата проверены в двух движках; старый совместный бой и отдельный побег не сломались.
- Исправлено число слотов экипировки копии гостевого персонажа на хосте (проверены восемь слотов героя). Отдельная награда гостя сохраняется после завершения боя хоста.
- Ограничения: вступление хоста в отдельный бой гостя и два отдельных боя на одной карте ещё не поддерживаются. При поражении в самостоятельном бою гость пока возвращается на карту с 1 HP; полноценный сценарий гибели позже. 115 автоматических тестов.

### v0.28-alpha
- 40 проверенных одноразовых находок на шести картах теперь можно подбирать на разных локациях вне боя. Один игрок подбирает, награду получают оба; повторный подбор не выдаёт предметы снова.
- В двух настоящих клиентах проверены находка гостя на другой карте, находка хоста, повторный запрос и последующее посещение карты хостом. Проверка подбора на одной карте также прошла; 107 автоматических тестов.

### v0.27-alpha
- У гостя при входе и повторном вступлении в бой воспроизводится штатная анимация перехода оригинальной игры. Используются только локальные ресурсы игры; боевую логику не меняли.
- В реальном движке проверены два перехода карта → бой → карта подряд, а также восстановление обычного состояния гостя. 103 автоматических теста прошли.

### v0.26-alpha
- Радиус совместного боя — 5 клеток. Дальний игрок остаётся на карте, может подойти к метке BATTLE и вступить в уже начавшийся бой. Проверено ручное вступление гостя и повторное вступление хоста после побега, а также обе стороны в реальном ATB-движке.
- Раздельный побег для обоих игроков: неудачный побег не завершает бой, успешный выводит только одного. Награду получает оставшийся участник; сбежавший игрок может ходить по текущей карте и снова вступить после выхода из радиуса.
- У гостя играет штатная музыка битвы из его установленной игры, после боя или побега восстанавливается музыка карты. Добавлена метка BATTLE и устранено мгновенное закрытие гостевого окна при краткой рассинхронизации кадров.
- Пока не поддерживаются два независимых боя одновременно и переходы между картами во время боя партнёра. Анимация визуального перехода при позднем вступлении будет добавлена отдельно.
- 103 автоматических теста прошли; ручная проверка двумя клиентами на одном ПК подтверждена.

### v0.25-alpha
- После начальной зоны общий прогресс, сумка и герой гостя подключаются автоматически. Игроки сохраняют возможность находиться в разных локациях, следование за хостом включается и выключается F8. Справа сверху показан статус ON/OFF. Проверено в настоящем игровом движке, включая числовой сюжетный прогресс между разными картами.
- Участие в бою по расстоянию и вступление в уже начатый бой пока разрабатываются.

### v0.24-alpha
- Добавлена синхронизация числового сюжетного счётчика, новых флагов и 6 проверенных страниц сюжетных событий. Оба игровых движка прошли две последовательные ветки диалога NPC, старый кооп-сейв загружен, новый счётчик восстановлен из сохранения.
- Пароль игровой сессии теперь виден при вводе в запускаторе и не сохраняется в файлах. Оба игрока должны обновиться до 0.24-alpha.

### v0.23.2-alpha
- Запускатор повторяет вопрос при неправильном выборе роли, действия, подтверждения, IP, пути, имени, сохранения или пароля. Только явный отказ отменяет запуск. Исправление совместимо с сетевым протоколом v0.23.1-alpha.

### v0.23.1-alpha
- Добавлен запускатор `Start-Coop.cmd`: выбор роли, пути игры, установка/обновление и запуск без длинных команд. Проверена установка обеих ролей и запуск двух обычных игровых окон через этот путь. Сами игровые механики не менялись.

### v0.23-alpha (предварительная версия для тестирования)
- Инвентарь увеличен до 2048 различных типов предметов. Все 1150 типов из реальной базы игры протестированы в двух клиентах. Большие сетевые сообщения разрешены только для инвентаря, добавлена оптимизация повторной передачи; протокол v2.
- v0.22: общие фиксированные находки на карте, 40 проверенных одноразовых событий, совместимость старых кооп-сейвов и сохранение новых находок.
- v0.21: характеристики и экипировка гостя сохраняются и восстанавливаются, штатное надевание и снятие снаряжения, синхронизация выделенного варианта диалога и подтверждение хостом.
- Раньше: штатные боевые команды гостя, раздельные сумки, независимые случайные броски лута игровым движком, автоматическое следование, проверенные бои и NPC, кооперативные сохранения.

Пока не подтверждены: подключение с двух физических ПК, полное прохождение сюжета и всех квестов, установка на другие сборки игры.

---

## English

### v0.55-alpha (experimental alpha)
- Experimental full game 1.4 source profile added. Normal 1.4 installation and launch remain intentionally blocked; the previously supported build remains available.
- Separately supervised native tests reached distinct original classes, personal original rewards, co-op join and independent movement with F8 off; final test closure failed. In a separate manual session the user observed two players online on map 1; the harness ended with a file error, not a complete proof.
- Exact native-only local transition M51/e33 admission added to the experimental profile; native execution is not yet verified.
- Additional fail-closed guest input work remains in private testing and is excluded here. Full campaign, battles, normal 1.4 launch and Steam are not qualified.

### v0.53-alpha
- v0.53 adds shared activation of the third reviewed bonfire (map 53, event 13). A nearby guest may request activation, and each player rests separately through the original menu. A partner’s rest does not change the other player’s HP, inventory or respawn location. Two real game clients on one PC verified shared activation, separate rest, a new 95-key F5 checkpoint and loading the reviewed 93-key checkpoint. Full game v1.4 is not yet supported.

### v0.52-alpha
- v0.52 shows native actor status and buff icons with remaining-turn counts to the guest in shared battles. Native tests verified guard and an attack buff in a host-started battle, and an enemy attack debuff in a guest-started battle, including countdown and disappearance. This is display-only; the battle owner still controls combat mechanics.
- Tested against the previously supported game build; full game v1.4 is not yet supported. Native verification of every effect and encounter is still pending.

### v0.51-alpha
- v0.51 adds shared activation of the second reviewed bonfire (map 37, event 18). A nearby guest may request activation, and each player rests independently using the original menu. Native tests verified a new 93-key F5 checkpoint, cross-map restoration with a newly launched guest, and loading a reviewed 91-key checkpoint without repeated rewards. Each player's recovery, consumables and respawn state remain separate.
- Four native phases passed on two game copies on one PC; ordinary saves were unchanged. Other bonfires and full campaign coverage remain unverified.

### v0.50-alpha
- Added only the reviewed map 53 (event 15, troop 8) guest-started shared battle: one enemy with 600 HP and 50 MP. Nine exact encounters are now covered.
- Two real game clients on one PC verified original enemy actions #7/60, host joining within five tiles, skill #9 for both players, native victory and separate rewards of 250 souls each without duplicate grants. Ordinary saves were unchanged.
- Other troop 8 encounters and the stealth branch are not expanded. The experimental mode remains off by default. Full campaign and physical two-PC play remain unverified.

### v0.49-alpha
- Added shared activation for one bonfire (map 29, event 15), preserving individual original rest. Native tests verified no personal state changes on activation, separate rest by both players, creation of a 91-key F5 checkpoint, restoration with a fresh guest and compatibility with a reviewed prior 90-key co-op checkpoint. Original checkpoint files remained unchanged.

### v0.48-alpha
- Normal shared combat now handles enemy #5 ↔ #7 transformations in two reviewed original encounters: map 51/event 16 and map 53/event 19, troop 4. The host runs the original transformation and the guest sees the same enemy and original sprite without restarting the battle.
- Joint starts and guest late joins after transformation (a real step from six to five tiles), the reverse transformation, fresh action selection and stale command rejection were verified in both encounters.
- Four native tests with two game copies on one PC ended in victory: 338 souls per player, no duplicate rewards or changes to ordinary saves. Other transforming bosses, the full campaign and multiplayer across two physical PCs remain unverified.

### v0.47-alpha
- Added map 37 (event 8), troop 70: three instances of enemy #41. Experimental guest-started battles now cover eight reviewed encounters.
- On two real game clients on one PC, both players used original skill #9 against all living enemies, including the guest action after two enemies had died. Verified victory and separate rewards of 900 souls each, without duplicate grants. Ordinary saves were unchanged.
- The mode remains experimental and off by default; full campaign and physical two-PC play remain unverified.

### v0.46-alpha
- Each player independently enters a name, completes the original introduction and chooses a class; no separate appearance picker. Shared progress, bag, character and following remain inactive throughout the original introduction, including the final scene after transfer to Map1.
- The guest character is synchronized before its bag. A mismatched rejoining character cannot import previous inventory or progress; F8 remains off by default and manual F9 is available on the first safe map.
- On two real game clients connected online on one PC, verified original actor3/class2 and actor9/class8 selection, distinct native starting rewards, the introduction through maps 97/98, initial synchronization and independent movement. A separate disposable native ordinary-save creation and reload, rejoin to the same session and preservation of class and bag without a second seed were verified; the save file stayed unchanged. Not every older save or physical two-PC session has been verified.

### v0.45-alpha
- v0.45 adds reviewed troops 65 and 69 on map 37 (event 8). Guest-started shared battles now cover seven exact encounters; troop 70 remains an independent guest fight.
- Map 51 (event 95): both players see the original six-option menu. The host chooses one reward, granted exactly once to both. Disconnecting before confirmation blocks the grant.
- After a synchronized guest disconnects, the host can continue playing and press F5 in a safe state with autosave off. Rejoin is verified against the same still-running session; unfinished battles are not automatically recovered.
- Verified F5 after the story reward, restoring world, host position and each player's bag/character state with a freshly launched guest, without regranting the reward. A reviewed legacy 89-key co-op checkpoint also loads; guest position is not persisted.
- Full campaign, extra players, new classes and physical two-PC play remain unverified.

### v0.44-alpha
- v0.44 adds troop 68 on map 37 (event 8) and native skill #9 in experimental guest-started battles: certain-hit, all living enemies, no MP/TP cost. Native victory verified, 300 souls per player.
- Starting or updating the same game copy is blocked while it is open or another co-op operation holds it. If the network bridge stops, the game is not closed automatically.
- Hardened Python bridge file writes with unique, exclusively created temporary filenames; existing destination kept on write failure. Verified using a synthetic hardlink.
- Guest-started joint battles remain experimental and off by default. Troops 69/70, the complete campaign and physical two-PC play are not yet verified.

### v0.43-alpha
- Fixed map transitions: old partner sprites and signals disappear; F8 and the panel use current data.
- Improved reconnect: a guest cannot occupy the host role; old coordinates do not authorize new actions until fresh position evidence arrives. Same-process reconnection verified in a controlled native test.
- Added experimental skill #30 (12 MP, all living enemies), verified in two native scenarios.
- Extended one story sequence on the first map: the host executes the original NPC route and the guest receives the shared scene state without personal inventory or transfer changes.
- Diagnostics display two short session/package comparison codes. Fixed snapshot size handling for long names.
- Optional local game-update observation, disabled by default, reports map/battle/graphics progress without controlling windows.
- Fixed install rollback when writing the new version fails: newly created empty mod folders no longer block a retry; existing user files are not removed.

### v0.42-alpha
- New partner panel: health (HP), mana (MP), location name (map number if unavailable), distance and connection status. Stale data is explicitly marked instead of showing old values as current.
- Quick map signals: Ctrl+F6 — “Here”, Shift+F6 — “Danger”, Ctrl+Shift+F6 — “Wait”. The marker appears for your partner on the same map and disappears automatically. Plain F6 still works as before.
- The experimental guest-started battle mode supports one more skill (No. 28). Live target selection and the 6 MP cost were verified. Rewards remained separate in the test battle: 48 souls for each player.
- Experimental guest-started battles: fixed target selection and victory settlement in two reviewed multi-enemy encounters on map 37. Actual native victories yielded 600 and 900 souls respectively.
- Improved synchronization for one dialogue on the first map. The host runs the original dialogue and the guest sees it in the normal game window. Personal branches that change items or move a player are not executed remotely.
- The connection is checked regularly. If it is lost, the mod does not indefinitely show the peer as connected. Reconnection uses the existing manual flow, not automatic reconnect.
- Game launch verifies the installed mod version and shipped files. If the game copy is outdated, close it, choose “Install / update” in the launcher and try again. Both players need the same mod release.
- Opt-in experimental separate co-op autosave: native commit and reload, busy host event, guest movement and disconnect deferral verified. Ordinary saves are untouched. The guest’s old position is not persisted.

### v0.41-alpha
- Launcher connection diagnostics: read-only game archive, required role/mode modules, installer metadata and exact script hash checks. The guest may explicitly request one TCP check of a selected private numeric host IP and port, with no login, password, token or gameplay slot. TCP acceptance does not prove game login. Diagnostic results and known refusal messages do not expose secrets or addresses in the report. No network scans or firewall changes.
- The host can choose a verified co-op checkpoint by date, map and X/Y in the launcher and confirm the exact generation; exact manual ID entry remains available. Related .json/.tsv/.rvdata2 files are validated before start, and native load checks save size and SHA-256 before Marshal. Controlled native scenarios verified exact restoration for both clients and rejection of damaged, missing and wrong-size files. Autosave is not implemented yet.
- The actual `Start-Coop.cmd` entry point was verified for diagnostics, exact checkpoint selection and cancellation.
- Automated tests: 323 passed, 1 skipped (324 total), no failures/errors; Windows symlink creation permission was unavailable for one test. Full campaign coverage, long sessions on two physical PCs and additional experimental encounters remain unverified.

### v0.40-alpha
- Experimental guest-started battle: the host can join a fight already started by the guest in two reviewed map 51 encounters (events 13/14). The guest's native engine owns the battle; inventories, souls and randomized loot remain separate. Off by default; both players must explicitly enable it.
- Individual escape was verified in the real engine. Experimental inputs are limited to attack/guard, skills #14/15/25/33/34 and item #1. Not all skills, items or encounters are supported.
- F5 is rejected during active reverse battles; a separate post-battle co-op checkpoint commit was verified. A controlled native restart test restored both separate inventories and character states exactly, without duplicate rewards. Automatic continuation of an unfinished fight after connection loss is not verified.
- Guest-started shared victory and normal independent guest victory were verified. All 281 automated tests passed. Full campaign coverage and physical two-PC play are not verified.

### v0.39-alpha
- Map 101 event 16: four shared story-object stages followed by a one-time reward for both players. Either can claim it. Full inventories and partial grant failures roll back without losing progress or duplicating rewards; existing checkpoints are supported. Both claimants tested; no claim of NG+ route-reset parity.
- Map 37 event 75: the guest now sees the original first NPC dialogue. The temporary presentation flag remains local and is restored after the dialogue.
- Three paired real-engine scenarios and 178 automated tests.

### v0.38-alpha
- Added dialogue synchronization for eight reviewed events on map 53. The host's native game selects the text branch; the guest mirrors the original dialogue window and closes with the host. Personal flags remain separate.
- Four paired real-engine scenarios passed (both conditions, repeat line, second event); 172 automated tests. Broader story coverage remains in progress.

### v0.37-alpha
- Reviewed map 101 event 15: both original choice branches synchronize two story flags and unlock the next stage for both players. Personal variables, inventories and positions remain separate; old checkpoints are supported.
- Both choices were verified in two running game clients. 170 automated tests. Broader story coverage remains in progress.

### v0.36-alpha
- Two stages of a map 51 story chain are synchronized: event 95 followed by 96 or 97. Both players see the original choice window; the host decides, then both receive the NPC stage and story flags. Separate inventories are preserved; later unreviewed pages remain host-only.
- Fixed lost confirmations when quickly accepting two consecutive identical choice windows. Decisions are delivered in order and tied to the correct native window; the guest cannot independently confirm. Previous co-op checkpoints remain compatible.
- Both original event variants and consecutive choices verified in the real engine. 167 automated tests passed. Joining a guest-owned fight is still in development.

### v0.35-alpha
- When both players lose a reviewed native encounter, each respawns at their own bonfire and loses their own souls. The host executes the original defeat branch exactly once; the guest runs a separate native recovery with its own inventory and character isolated.
- Verified in the real map 51 encounter, including separate inventories, no victory reward and guest rollback on pre-commit cancellation. Unreviewed custom death scripts are not expanded. 160 automated tests passed.

### v0.34-alpha
- A defeated participant remains in the shared battle as a spectator while their partner continues. Fixed ATB waiting on a dead actor, dynamic target offers and the guest skill list. Native Raise works both directions and the revived player can attack again.
- If the partner wins without revival, the defeated player respawns at their own bonfire and loses souls. The survivor retains their state and reward. Guest recovery is committed and acknowledged by both clients with reviewed native item refill and pre-commit rollback. Successful Raise does not trigger a second death.
- Real battles verified with continuously minimized guest and host windows, including revival, attack and settlement. 147 automated tests passed. Native whole-party defeat works; full guest respawn for this case remains in development.

### v0.33-alpha
- On the same map, the guest may start an independent fight first when the players are more than five tiles apart. The host can start a different encounter, but not the same enemy.
- Both fight orders, duplicate encounter prevention, and guest death-cancellation recovery verified in the real engine. 128 automated tests passed. Joining a guest-owned fight is not yet supported.

### v0.32-alpha
- If a battle lease is cancelled before the death result is acknowledged, the guest restores the pre-death snapshot; verified in the real engine with a simulated server-side disconnect.
- Restored the original independent guest death sequence: loss of souls and respawn in the guest's own engine without interrupting the host's battle.
- Safe 1 HP fallback restores guest state on an unsupported death sequence or script error. Real-engine death, injected error recovery and victory regression verified.
- 122 automated tests. Joining a guest-owned native fight is not yet supported.

### v0.31-alpha
- Independent battles expanded from 11 to all 32 previously reviewed battle events. Twenty randomized encounters on map 37 select the original enemy group according to the host's encounter conditions, without overwriting the guest's story variables or switches.
- Real-engine victory in the first enemy group, escape in the second, and the special map 29 encounter (original stealth reset and empty battle with no reward) verified.
- Host joining a guest-native fight and the full original defeat sequence remain in development. 120 automated tests.

### v0.30-alpha
- While the host is already fighting, the guest can start a different reviewed encounter on the same map more than five tiles away. Within five tiles, the existing co-op join remains; the same enemy cannot be leased into two fights even if client coordinates differ.
- The host sees a separate `GUEST BATTLE` map marker. Host joining a guest-native fight and the reverse order of independent fights on the same map remain in development.
- Real-engine same-map independent battles, guest victory, same-enemy denial and the marker were verified. 118 automated tests.

### v0.29-alpha
- Experimental independent battles on separate maps: the guest starts 11 reviewed ordinary encounters in its own real game engine, while the host can fight in parallel. Victory, escape, defeat and state handoff verified in two engines; existing shared combat and individual escape regression passed.
- Fixed guest clone equipment slots on the host (eight-slot actor verified). Guest rewards are finalized once the host finishes its fight.
- Limits: host joining a guest-owned battle and simultaneous independent battles on the same map are not yet supported. Solo defeat temporarily returns the guest to the map with 1 HP; the full original death sequence is pending. 115 automated tests.

### v0.28-alpha
- The 40 reviewed one-time pickups on six maps now work across separate maps outside battle. Both players get the fixed reward once, whichever player collects it.
- Two actual game clients verified remote guest pickup, host pickup, rejected duplicate request and later host visit. Same-map pickup regression passed; 107 automated tests.

### v0.27-alpha
- The guest now sees the original game's battle-entry animation when joining and rejoining a fight. Only local game resources are used; combat logic is unchanged.
- Two consecutive map → fight → map transitions and restoration of guest world state were verified in the real engine. All 103 automated tests passed.

### v0.26-alpha
- Five-tile co-op battle radius. A distant player stays on the map, approaches the BATTLE marker and joins an ongoing fight. Manual guest joining and host rejoining after escape verified, plus both directions in the actual ATB engine.
- Independent escape for both players: failure does not end the fight; success removes only the escaping player. The remaining participant receives rewards; the escaped player can walk around the current map and rejoin after leaving the radius.
- Guest battle music uses the existing local game audio and map music is restored after battle or escape. Added BATTLE marker and reduced preview flicker during short snapshot mismatches.
- Concurrent independent fights and cross-map travel during the partner's battle are not yet supported. Visual battle entrance animation will be added separately.
- 103 automated tests passed; manual two-client test on one PC verified.

### v0.25-alpha
- Guest progress, inventory and character now activate automatically after the introductory map. Players can explore separate maps; F8 toggles optional host following, with an upper-right ON/OFF indicator. Verified in the real engine including numeric story state between different maps.
- Distance-based battle participation and joining an ongoing battle are still in development.

### v0.24-alpha
- Synchronize a numeric story counter, additional flags and six reviewed story event pages. Both game engines completed two successive NPC dialogue branches; a previous co-op save was loaded and the new counter survived saving and restoring.
- The session password is now visible while typing in the launcher and is not stored in files. Both players must update to 0.24-alpha.

### v0.23.2-alpha
- Launcher retries invalid role, action, confirmation, IP, path, name, checkpoint and password input instead of closing. Explicit decline still cancels. Compatible with the v0.23.1-alpha network protocol.

### v0.23.1-alpha
- Added `Start-Coop.cmd`: choose role and game folder, install/update, and start without long commands. Both role installations and normal game launch tested on two clients. Game mechanics unchanged.

### v0.23-alpha (developer preview)
- Inventory expanded to 2,048 distinct entries (all 1,150 real database IDs tested in two clients); large payloads limited to inventory frames, revision caching, protocol v2.
- v0.22: shared fixed map pickups, 40 reviewed one-time events, old checkpoint migration and new pickup save/restore.
- v0.21: guest stats and equipment save/restore, native equip and unequip, synchronized dialogue cursor and host decision.
- Earlier: native guest battle commands, separate bags, independent original-engine random drop rolls, automatic follow, reviewed battle and NPC events, shared checkpoints.

Not yet verified: a separate physical-PC session, complete campaign or quest coverage, production-grade installation for other game builds.
