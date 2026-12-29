"""Friendly Windows setup and launch wizard; no password is stored by this UI."""
import argparse,asyncio,re,sys,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install_mods import install
from portable_session import host,guest,trusted_address,game_fingerprint
from connection_diagnostics import diagnose,render_report,render_start_failure
from checkpoint_repo import checkpoint_local_path,CheckpointPathError
from checkpoint_picker import (NEW_LABEL,PAGE_SIZE,index_checkpoints,checkpoint_page,page_status,
                               verify_checkpoint_choice,CheckpointSelectionError)

def clean_path(value):
    value=str(value).strip().strip('"')
    if not value:raise ValueError('Choose a game folder / Выбери папку игры')
    return Path(value).expanduser().resolve()

def resolve_work_folder(game,role,value=''):
    if role=='host':
        raw=Path(str(value).strip().strip('"')).expanduser() if str(value).strip() else game.parent/(game.name+'-coop-'+role)
        try:work=checkpoint_local_path(raw)
        except CheckpointPathError as exc:raise CheckpointSelectionError('unsafe') from exc
    else:work=clean_path(value) if str(value).strip() else game.parent/(game.name+'-coop-'+role)
    if work==game or game in work.parents or (work.exists() and not work.is_dir()):
        raise ValueError('Выбери отдельную папку коопа / Choose a separate work folder')
    return work

def launch_plan(role,game,work,address,name,password,trusted=False,checkpoint='',reconnect=False,reverse_alpha=False,checkpoint_fingerprint=None,autosave=False):
    if type(reverse_alpha) is not bool:raise ValueError('Invalid experimental reverse mode')
    if type(autosave) is not bool or (autosave and role!='host'):raise ValueError('Только хост включает автосохранение / Only host enables autosave')
    if role not in ('host','guest'):raise ValueError('Invalid role / Неверная роль')
    game=clean_path(game)
    if not (game/'Game.exe').is_file():raise ValueError('Game.exe not found / Game.exe не найден')
    work=resolve_work_folder(game,role,work)
    addr=trusted_address(str(address).strip())
    if not addr.is_loopback and not trusted:raise ValueError('Confirm a private LAN or encrypted VPN / Подтверди частную сеть или защищённый VPN')
    if not addr.is_loopback and len(password)<12:raise ValueError('Password must contain at least 12 characters / Пароль минимум 12 символов')
    name=name.strip()
    if not 1<=len(name)<=24 or not name.isprintable():raise ValueError('Player name must be 1–24 characters / Имя от 1 до 24 символов')
    checkpoint=str(checkpoint).strip() if checkpoint else ''
    choice=None
    if checkpoint:
        if role!='host':raise ValueError('Только хост выбирает кооп-сейв / Only host chooses a checkpoint')
        choice=verify_checkpoint_choice(work,checkpoint,checkpoint_fingerprint)
    elif checkpoint_fingerprint is not None:raise CheckpointSelectionError('changed')
    if reconnect and role!='guest':raise ValueError('Only guest can reconnect / Переподключиться может только гость')
    return argparse.Namespace(role=role,game=game,work=work,address=str(addr),port=38765,name=name, trusted_private_network=trusted,resume_checkpoint=choice.generation if choice else None,reconnect=reconnect,reverse_alpha=reverse_alpha,checkpoint_fingerprint=choice.fingerprint if choice else None,checkpoint_label=choice.label if choice else None,autosave=autosave)

def run_plan(plan,password):
    asyncio.run((host if plan.role=='host' else guest)(plan,password))

def run_diagnostics(game,role,reverse_alpha=False,address='',trusted=False,tcp_requested=False):
    report=asyncio.run(diagnose(game,role,reverse_alpha,address,trusted,tcp_requested))
    return render_report(report)

def safe_start_failure(exc):
    if isinstance(exc,CheckpointSelectionError):return str(exc)
    return render_start_failure(exc)


def ask_choice(prompt,choices):
    while True:
        value=input(prompt).strip().lower()
        if value in choices:return value
        print('Неверный вариант. Попробуй ещё раз: '+', '.join(choices)+' / Invalid choice. Try again.')

def ask_valid(prompt,validator,read=None):
    if read is None:read=input
    while True:
        try:return validator(read(prompt).strip())
        except (ValueError,OSError) as exc:print(str(exc)+' — попробуй ещё раз / try again.')

def choose_checkpoint_console(work):
    """Explicit generation choice; numeric slots are local to the shown page."""
    index=None;page=None;offset=0
    while True:
        if index is None:
            try:index=index_checkpoints(work);page=checkpoint_page(index,offset)
            except CheckpointSelectionError as exc:print(str(exc));page=None
        elif page is None:page=checkpoint_page(index,offset)
        print('Сохранения коопа / Co-op checkpoints')
        print(NEW_LABEL)
        if page:
            for i,choice in enumerate(page.choices,1):print(f'{i}. {choice.label}')
            print(page_status(index,page))
            if page.next_offset is not None:print('N. Следующая / Next page')
            if offset:print('P. Предыдущая / Previous page')
        print('M. Ручной ввод ID / Manual ID; R. Обновить / Refresh; Q. Отмена / Cancel')
        value=input('Выбери момент (Enter = новая игра) / Choose save (Enter = new): ').strip()
        if value in ('','0'):return '',None
        if value.lower()=='q':return None
        if value.lower()=='r':index=None;page=None;offset=0;continue
        if value.lower()=='n' and page and page.next_offset is not None:offset=page.next_offset;page=None;continue
        if value.lower()=='p' and offset:offset=max(0,offset-PAGE_SIZE);page=None;continue
        try:
            if value.lower()=='m':
                value=input('Точное имя coop-... (Enter = назад) / Exact checkpoint ID (Enter = back): ').strip()
                if not value:continue
            if value.isascii() and value.isdigit() and page and len(value)<=3 and 1<=int(value)<=len(page.choices):
                old=page.choices[int(value)-1]
                choice=verify_checkpoint_choice(work,old.generation,old.fingerprint)
            else:choice=verify_checkpoint_choice(work,value)
        except CheckpointSelectionError as exc:print(str(exc));continue
        print('Выбрано / Selected: '+choice.label)
        if ask_choice('Загрузить именно это сохранение? / Resume this exact save? (y/n): ',('y','n'))=='y':
            return choice.generation,choice.fingerprint

def console():
    print('Black Souls II Co-op — setup / настройка')
    role={'1':'host','2':'guest'}[ask_choice('1 — Host / хост; 2 — Guest / гость: ',('1','2'))]
    def game_folder(value):
        game=clean_path(value)
        if not (game/'Game.exe').is_file():raise ValueError('Game.exe не найден / Game.exe not found')
        return game
    raw_game=input('Game folder / папка игры: ').strip().strip(chr(34))
    print('Close the game first / Сначала закрой игру')
    action=ask_choice('1 - Install or update / Установить или обновить; 2 - Start / Запустить; 3 - Diagnostics / Диагностика: ',('1','2','3'))
    if action=='3':
        mode=ask_choice('Experimental guest-started battle? / Экспериментальный бой гостя? (y/n, default n): ',('y','n',''))=='y'
        check=role=='guest' and ask_choice('Test one private host IP and port? No login. / Проверить один частный IP хоста и порт? Без входа. (y/n, default n): ',('y','n',''))=='y'
        address=input('Private host IP / Частный IP хоста: ').strip() if check else ''
        trust=check and (address=='127.0.0.1' or ask_choice('Trusted private LAN or encrypted VPN? / Доверенная сеть или защищённая VPN? (y/n): ',('y','n'))=='y')
        print(run_diagnostics(raw_game,role,mode,address,trust,check))
        return
    try:game=game_folder(raw_game)
    except (ValueError,OSError) as exc:
        print(str(exc))
        game=ask_valid('Game folder / папка игры: ',game_folder)
    if ask_choice('Game closed? / Игра закрыта? (y/n): ',('y','n'))=='n':return
    if action=='1':
        print(install(game,role,update=True))
        if ask_choice('Start now? / Запустить сейчас? (y/n): ',('y','n'))=='n':return
    addr=ask_valid('Private host IP / Частный IP хоста (127.0.0.1 for local test): ',lambda val:trusted_address(val or '127.0.0.1'))
    trusted=addr.is_loopback or ask_choice('Trusted LAN or encrypted private VPN? / Доверенная сеть или защищённый частный VPN? (y/n): ',('y','n'))=='y'
    if not trusted:return
    def player_name(value):
        value=value or ('Host' if role=='host' else 'Guest')
        if not 1<=len(value)<=24 or not value.isprintable():raise ValueError('Имя от 1 до 24 символов / Name must be 1–24 characters')
        return value
    name=ask_valid('Player name / Имя игрока: ',player_name)
    work=ask_valid('Папка работы / Work folder (Enter = automatic / автоматически): ',lambda value:resolve_work_folder(game,role,value))
    checkpoint='';checkpoint_fingerprint=None
    if role=='host':
        selected=choose_checkpoint_console(work)
        if selected is None:return
        checkpoint,checkpoint_fingerprint=selected
    reconnect=role=='guest' and ask_choice('Reconnect? / Переподключение? (y/n): ',('y','n'))=='y'
    reverse_alpha=ask_choice('Экспериментальный бой, начатый гостем / Experimental guest-started battle (y/n, default n; одинаково у обоих / same for both): ',('y','n',''))=='y'
    autosave=role=='host' and ask_choice('Автосохранение (без боя, эксперимент, по умолчанию выкл.) / Idle co-op autosave (y/n, default n): ',('y','n',''))=='y'
    def password_value(value):
        if not addr.is_loopback and len(value)<12:raise ValueError('Пароль минимум 12 символов / Password must contain at least 12 characters')
        return value
    while True:
        try:password=password_value(input('Session password (visible) / Пароль сессии (видимый): '));break
        except ValueError as exc:print(str(exc)+' — попробуй ещё раз / try again.')
    try:
        plan=launch_plan(role,game,work,str(addr),name,password,trusted,checkpoint,reconnect,reverse_alpha,checkpoint_fingerprint,autosave)
        run_plan(plan,password)
    except Exception as exc:
        print(safe_start_failure(exc))
        return 1


UNSELECTED_LABEL='Выбери сохранение / Choose checkpoint'

def checkpoint_input(role,value,listed):
    """Resolve display labels only through the current published catalog."""
    value=value.strip()
    if role!='host':
        if value:raise ValueError('Только хост выбирает кооп-сейв / Only host chooses a checkpoint')
        return '',None
    if value in ('',NEW_LABEL):return '',None
    if value==UNSELECTED_LABEL:raise ValueError('Выбери новую игру или сохранение / Choose a new session or checkpoint')
    if value in listed:
        choice=listed[value]
        return choice.generation,choice.fingerprint
    return value,None  # exact handwritten ID; launch_plan verifies it


def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.title('Black Souls II Co-op');root.geometry('880x650');root.minsize(760,600)
    v={k:tk.StringVar(value=val) for k,val in {'role':'host','game':'','work':'','address':'127.0.0.1','name':'Player','password':'','checkpoint':NEW_LABEL}.items()}
    trusted=tk.BooleanVar(value=False);reconnect=tk.BooleanVar(value=False);reverse_alpha=tk.BooleanVar(value=False);closed=tk.BooleanVar(value=False);status=tk.StringVar(value='Выбери роль и папку игры / Choose role and game folder')
    autosave=tk.BooleanVar(value=False)
    running=False;scanning=False;scan_serial=0;catalog=None;next_offset=None;listed={}
    controls=[]
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True);frame.columnconfigure(1,weight=1)
    ttk.Label(frame,text='Black Souls II Co-op',font=('Segoe UI',18,'bold')).grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,12))
    ttk.Label(frame,text='Роль / Role').grid(row=1,column=0,sticky='w',pady=4)
    rolebox=ttk.Frame(frame);rolebox.grid(row=1,column=1,sticky='w')
    for value,label in (('host','Хост / Host'),('guest','Гость / Guest')):
        radio=ttk.Radiobutton(rolebox,text=label,variable=v['role'],value=value);radio.pack(side='left');controls.append(radio)
    fields=[('game','Папка игры / Game folder'),('work','Папка работы / Work folder'),('address','IP хоста / Host IP'),('name','Имя / Player name'),('password','Пароль / Password'),('checkpoint','Кооп-сейв / Checkpoint')]
    for row,(key,label) in enumerate(fields,2):
        ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=5)
        if key=='checkpoint':
            checkpoint_box=ttk.Combobox(frame,textvariable=v[key],values=(NEW_LABEL,),state='normal')
            checkpoint_box.grid(row=row,column=1,sticky='ew',padx=8)
            checkpoint_tools=ttk.Frame(frame);checkpoint_tools.grid(row=row,column=2,sticky='w')
            refresh_btn=ttk.Button(checkpoint_tools,text='Список / List',command=lambda:scan_page(False));refresh_btn.pack(side='left')
            more_btn=ttk.Button(checkpoint_tools,text='Ещё / More',command=lambda:scan_page(True));more_btn.pack(side='left')
        else:
            entry=ttk.Entry(frame,textvariable=v[key],show='');entry.grid(row=row,column=1,sticky='ew',padx=8);controls.append(entry)
        if key in ('game','work'):
            def choose(k=key):
                path=filedialog.askdirectory(parent=root)
                if path:v[k].set(path)
            browse=ttk.Button(frame,text='Обзор / Browse',command=choose);browse.grid(row=row,column=2);controls.append(browse)
    for row,label,var in ((8,'Игра закрыта / Game is closed',closed),(9,'Доверенная сеть или частный VPN / Private LAN or encrypted VPN',trusted),(10,'Переподключение гостя / Reconnect guest',reconnect),(11,'Экспериментальный бой гостя (включить у обоих) / Experimental guest-start battle (both players)',reverse_alpha)):
        check=ttk.Checkbutton(frame,text=label,variable=var);check.grid(row=row,column=0,columnspan=3,sticky='w',pady=4);controls.append(check)
    autosave_box=ttk.Checkbutton(frame,text='Автосохранение вне боя (эксперимент) / Idle autosave (host only)',variable=autosave)
    autosave_box.grid(row=12,column=0,columnspan=3,sticky='w',pady=4)
    ttk.Label(frame,text='IP 127.0.0.1 - только для одного ПК / Same-PC test only',foreground='#555').grid(row=13,column=0,columnspan=3,sticky='w',pady=4)
    buttons=ttk.Frame(frame);buttons.grid(row=14,column=0,columnspan=3,sticky='ew',pady=13)

    def sync_controls():
        for control in controls:control.config(state='disabled' if running else 'normal')
        host_role=v['role'].get()=='host'
        if not host_role:autosave.set(False)
        autosave_box.config(state='normal' if host_role and not running else 'disabled')
        checkpoint_box.config(state='disabled' if running or not host_role else 'normal')
        refresh_btn.config(state='normal' if host_role and not running and not scanning else 'disabled')
        more_btn.config(state='normal' if host_role and not running and not scanning and next_offset is not None else 'disabled')
        install_btn.config(state='disabled' if running or scanning else 'normal')
        start_btn.config(state='disabled' if running or scanning else 'normal')
        diag_btn.config(state='disabled' if running or scanning else 'normal')

    def invalidate_catalog(*_):
        nonlocal scan_serial,scanning,catalog,next_offset,listed
        scan_serial+=1;scanning=False;catalog=None;next_offset=None;listed={}
        prior=v['checkpoint'].get()
        checkpoint_box.config(values=(NEW_LABEL,))
        if v['role'].get()!='host':v['checkpoint'].set('')
        elif prior in ('',NEW_LABEL):v['checkpoint'].set(NEW_LABEL)
        else:
            v['checkpoint'].set(UNSELECTED_LABEL)
            status.set('Выбор сброшен. Выбери сохранение заново / Selection cleared; choose again')
        sync_controls()

    def scan_page(more=False):
        nonlocal scan_serial,scanning,catalog,next_offset,listed
        if running or scanning or v['role'].get()!='host':return
        try:
            game=clean_path(v['game'].get())
            if not (game/'Game.exe').is_file():raise ValueError('Game.exe не найден / Game.exe not found')
            work=resolve_work_folder(game,'host',v['work'].get())
        except (ValueError,OSError) as exc:messagebox.showerror('BS2 Co-op',str(exc),parent=root);return
        if more:
            if catalog is None or next_offset is None:return
            old_index=catalog;offset=next_offset
        else:
            invalidate_catalog();old_index=None;offset=0
        scan_serial+=1;serial=scan_serial;scanning=True
        status.set('Проверка сохранений... / Verifying checkpoints...');sync_controls()
        def finish_scan(index,page,error):
            nonlocal scanning,catalog,next_offset,listed
            if serial!=scan_serial or v['role'].get()!='host':return
            scanning=False
            if error:status.set(error);sync_controls();return
            catalog=index;next_offset=page.next_offset
            for choice in page.choices:
                label=f'{len(listed)+1}. {choice.label}';listed[label]=choice
            checkpoint_box.config(values=(NEW_LABEL,*listed))
            status.set(f'Доступно / Available: {len(listed)} | '+page_status(index,page));sync_controls()
        def scan_task():
            try:
                index=old_index if old_index is not None else index_checkpoints(work)
                page=checkpoint_page(index,offset)
                root.after(0,finish_scan,index,page,None)
            except (ValueError,OSError) as exc:
                try:root.after(0,finish_scan,None,None,str(exc))
                except (tk.TclError,RuntimeError):pass
            except (tk.TclError,RuntimeError):pass
        threading.Thread(target=scan_task,daemon=True).start()

    def finish(message,error=False):
        nonlocal running
        running=False;status.set(message);sync_controls()
        if error:messagebox.showerror('BS2 Co-op',message,parent=root)

    def worker(action):
        nonlocal running
        if running or scanning:return
        if action!='diagnose' and not closed.get():
            messagebox.showwarning('BS2 Co-op','Закройте игру перед запуском. / Close the game first.',parent=root)
            return
        try:
            role=v['role'].get()
            if action=='diagnose':
                # Do not resolve the path before read-only junction checks.
                game=v['game'].get().strip()
                address=v['address'].get().strip()
                mode=reverse_alpha.get()
                trust=trusted.get()
                check=False
                if role=='guest':
                    check=messagebox.askyesnocancel('BS2 Co-op',
                        'Проверить один указанный IP хоста и порт без входа?\nДа — локальная и сетевая проверка; Нет — только локальная.\n\nTest the selected host address and port without login?\nYes: local and TCP checks; No: local checks only.',
                        parent=root)
                    if check is None:return
            else:
                game=clean_path(v['game'].get());password=v['password'].get()
                if action=='start':
                    checkpoint,proof=checkpoint_input(role,v['checkpoint'].get(),listed)
                    inputs=(role,game,v['work'].get(),v['address'].get(),v['name'].get(),password,trusted.get(),checkpoint,reconnect.get(),reverse_alpha.get(),proof,autosave.get())
        except (ValueError,OSError) as exc:
            messagebox.showerror('BS2 Co-op',render_start_failure(exc) if action=='diagnose' else str(exc),parent=root)
            return
        running=True;status.set('Проверка / Checking' if action=='diagnose' else 'Подождите / Working')
        sync_controls()
        def run_selected(plan):
            try:run_plan(plan,password);root.after(0,finish,'Игра закрыта / Game closed',False)
            except Exception as exc:root.after(0,finish,safe_start_failure(exc),True)
        def after_plan(plan):
            if plan.resume_checkpoint and not messagebox.askyesno('BS2 Co-op','Загрузить именно это сохранение? / Resume this exact save?\n'+plan.checkpoint_label,parent=root):
                finish('Запуск отменён / Launch cancelled');return
            v['password'].set('')
            threading.Thread(target=run_selected,args=(plan,),daemon=True).start()
        def task():
            try:
                if action=='diagnose':
                    msg=run_diagnostics(game,role,mode,address,trust,check)
                    root.after(0,finish,'Проверка завершена / Check complete',False)
                    root.after(0,lambda:messagebox.showinfo('BS2 Co-op Diagnostics',msg,parent=root))
                elif action=='install':
                    root.after(0,finish,install(game,role,update=True),False)
                else:
                    # Hashing/checking the complete checkpoint stays off UI thread.
                    plan=launch_plan(*inputs);root.after(0,after_plan,plan)
            except Exception as exc:
                root.after(0,finish,str(exc) if action=='install' or (action=='start' and isinstance(exc,(ValueError,CheckpointSelectionError))) else safe_start_failure(exc),True)
        threading.Thread(target=task,daemon=True).start()
    install_btn=ttk.Button(buttons,text='Установить / Install or update',command=lambda:worker('install'));install_btn.pack(side='left',padx=(0,8))
    start_btn=ttk.Button(buttons,text='Играть / Play',command=lambda:worker('start'));start_btn.pack(side='left')
    diag_btn=ttk.Button(buttons,text='Диагностика подключения / Connection diagnostics',command=lambda:worker('diagnose'));diag_btn.pack(side='left',padx=(8,0))
    ttk.Label(frame,text='Можно выбрать из списка или ввести точное имя coop-... / Choose a row or type an exact checkpoint ID',foreground='#555').grid(row=15,column=0,columnspan=3,sticky='w',pady=4)
    ttk.Label(frame,textvariable=status,wraplength=820).grid(row=16,column=0,columnspan=3,sticky='w')
    for key in ('role','game','work'):v[key].trace_add('write',invalidate_catalog)
    sync_controls()
    def close():
        if running:messagebox.showinfo('BS2 Co-op','Сначала закрой игры. / Close the game window first.',parent=root)
        else:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);root.mainloop()

def main():
    try:
        if '--console' in sys.argv:return console() or 0
        try:gui()
        except (ImportError,ModuleNotFoundError):return console() or 0
    except (ValueError,OSError,EOFError,KeyboardInterrupt) as exc:
        print('BS2 Co-op:',str(exc));return 1
    return 0
if __name__=='__main__':sys.exit(main())
