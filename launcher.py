"""Friendly Windows setup and launch wizard; no password is stored by this UI."""
import argparse,asyncio,re,sys,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install_mods import install
from portable_session import host,guest,trusted_address,game_fingerprint

def clean_path(value):
    value=str(value).strip().strip('"')
    if not value:raise ValueError('Choose a game folder / Выбери папку игры')
    return Path(value).expanduser().resolve()

def launch_plan(role,game,work,address,name,password,trusted=False,checkpoint='',reconnect=False,reverse_alpha=False):
    if type(reverse_alpha) is not bool:raise ValueError('Invalid experimental reverse mode')
    if role not in ('host','guest'):raise ValueError('Invalid role / Неверная роль')
    game=clean_path(game)
    if not (game/'Game.exe').is_file():raise ValueError('Game.exe not found / Game.exe не найден')
    work=clean_path(work) if str(work).strip() else game.parent/(game.name+'-coop-'+role)
    if work==game:raise ValueError('Use a separate work folder / Выбери отдельную папку для данных мода')
    addr=trusted_address(str(address).strip())
    if not addr.is_loopback and not trusted:raise ValueError('Confirm a private LAN or encrypted VPN / Подтверди частную сеть или защищённый VPN')
    if not addr.is_loopback and len(password)<12:raise ValueError('Password must contain at least 12 characters / Пароль минимум 12 символов')
    name=name.strip()
    if not 1<=len(name)<=24 or not name.isprintable():raise ValueError('Player name must be 1–24 characters / Имя от 1 до 24 символов')
    if checkpoint:
        checkpoint=checkpoint.strip()
        if role!='host' or not re.fullmatch(r'coop-[0-9]{14}-[0-9]{8}',checkpoint):raise ValueError('Invalid host checkpoint / Неверное сохранение хоста')
        if not (work/'checkpoints'/(checkpoint+'.json')).is_file():raise ValueError('Co-op checkpoint not found / Кооп-сейв не найден')
    if reconnect and role!='guest':raise ValueError('Only guest can reconnect / Переподключиться может только гость')
    return argparse.Namespace(role=role,game=game,work=work,address=str(addr),port=38765,name=name, trusted_private_network=trusted,resume_checkpoint=checkpoint or None,reconnect=reconnect,reverse_alpha=reverse_alpha)

def run_plan(plan,password):
    asyncio.run((host if plan.role=='host' else guest)(plan,password))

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

def console():
    print('Black Souls II Co-op — setup / настройка')
    role={'1':'host','2':'guest'}[ask_choice('1 — Host / хост; 2 — Guest / гость: ',('1','2'))]
    def game_folder(value):
        game=clean_path(value)
        if not (game/'Game.exe').is_file():raise ValueError('Game.exe не найден / Game.exe not found')
        return game
    game=ask_valid('Game folder / папка игры: ',game_folder)
    print('Close the game first / Сначала закрой игру')
    action=ask_choice('1 — Install or update / Установить или обновить; 2 — Start / Запустить: ',('1','2'))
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
    def work_folder(value):
        folder=clean_path(value) if value else game.parent/(game.name+'-coop-'+role)
        if folder==game or (folder.exists() and not folder.is_dir()):raise ValueError('Выбери отдельную папку данных / Choose a separate work folder')
        return folder
    work=ask_valid('Work folder / Папка данных (Enter = automatic / автоматически): ',work_folder)
    def checkpoint_name(value):
        if value and (not re.fullmatch(r'coop-[0-9]{14}-[0-9]{8}',value) or not (work/'checkpoints'/(value+'.json')).is_file()):raise ValueError('Кооп-сейв не найден / Co-op checkpoint not found')
        return value
    checkpoint=ask_valid('Checkpoint name / Имя кооп-сейва (Enter = new / новая игра): ',checkpoint_name) if role=='host' else ''
    reconnect=role=='guest' and ask_choice('Reconnect? / Переподключение? (y/n): ',('y','n'))=='y'
    reverse_alpha=ask_choice('Экспериментальный бой, начатый гостем / Experimental guest-started battle (y/n, default n; одинаково у обоих / same for both): ',('y','n',''))=='y'
    def password_value(value):
        if not addr.is_loopback and len(value)<12:raise ValueError('Пароль минимум 12 символов / Password must contain at least 12 characters')
        return value
    while True:
        try:password=password_value(input('Session password (visible) / Пароль сессии (видимый): '));break
        except ValueError as exc:print(str(exc)+' — попробуй ещё раз / try again.')
    plan=launch_plan(role,game,work,str(addr),name,password,trusted,checkpoint,reconnect,reverse_alpha)
    run_plan(plan,password)


def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.title('Black Souls II Co-op');root.geometry('720x560');root.minsize(660,520)
    v={k:tk.StringVar(value=val) for k,val in {'role':'host','game':'','work':'','address':'127.0.0.1','name':'Player','password':'','checkpoint':''}.items()}
    trusted=tk.BooleanVar(value=False);reconnect=tk.BooleanVar(value=False);reverse_alpha=tk.BooleanVar(value=False);closed=tk.BooleanVar(value=False);status=tk.StringVar(value='Выбери роль и папку игры / Choose role and game folder');running=False
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True);frame.columnconfigure(1,weight=1)
    ttk.Label(frame,text='Black Souls II Co-op',font=('Segoe UI',18,'bold')).grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,12))
    ttk.Label(frame,text='Роль / Role').grid(row=1,column=0,sticky='w',pady=4)
    rolebox=ttk.Frame(frame);rolebox.grid(row=1,column=1,sticky='w')
    ttk.Radiobutton(rolebox,text='Хост / Host',variable=v['role'],value='host').pack(side='left')
    ttk.Radiobutton(rolebox,text='Гость / Guest',variable=v['role'],value='guest').pack(side='left')
    fields=[('game','Папка игры / Game folder'),('work','Папка данных / Work folder'),('address','IP хоста / Host IP'),('name','Имя / Player name'),('password','Пароль / Password'),('checkpoint','Кооп-сейв / Checkpoint')]
    for row,(key,label) in enumerate(fields,2):
        ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=5)
        entry=ttk.Entry(frame,textvariable=v[key],show='' );entry.grid(row=row,column=1,sticky='ew',padx=8)
        if key in ('game','work'):
            def choose(k=key):
                path=filedialog.askdirectory(parent=root)
                if path:v[k].set(path)
            ttk.Button(frame,text='Обзор / Browse',command=choose).grid(row=row,column=2)
    ttk.Checkbutton(frame,text='Игра закрыта / Game is closed',variable=closed).grid(row=8,column=0,columnspan=3,sticky='w',pady=4)
    ttk.Checkbutton(frame,text='Доверенная сеть или защищённый VPN / Private LAN or encrypted VPN',variable=trusted).grid(row=9,column=0,columnspan=3,sticky='w')
    ttk.Checkbutton(frame,text='Переподключить гостя / Reconnect guest',variable=reconnect).grid(row=10,column=0,columnspan=3,sticky='w')
    ttk.Checkbutton(frame,text='Экспериментальный бой гостя (включить у обоих) / Experimental guest-start battle (both players)',variable=reverse_alpha).grid(row=11,column=0,columnspan=3,sticky='w',pady=4)
    ttk.Label(frame,text='IP 127.0.0.1 — только тест на одном ПК / Same-PC test only',foreground='#555').grid(row=12,column=0,columnspan=3,sticky='w',pady=4)
    buttons=ttk.Frame(frame);buttons.grid(row=13,column=0,columnspan=3,sticky='ew',pady=13)
    def finish(message,error=False):
        nonlocal running
        running=False;status.set(message);install_btn.config(state='normal');start_btn.config(state='normal')
        if error:messagebox.showerror('BS2 Co-op',message,parent=root)
    def worker(action):
        nonlocal running
        if running:return
        if not closed.get():messagebox.showwarning('BS2 Co-op','Закрой игру перед запуском. / Close the game first.',parent=root);return
        try:
            role=v['role'].get();game=clean_path(v['game'].get());password=v['password'].get()
            if action=='start':
                plan=launch_plan(role,game,v['work'].get(),v['address'].get(),v['name'].get(),password,trusted.get(),v['checkpoint'].get(),reconnect.get(),reverse_alpha.get());v['password'].set('')
            else:plan=None
        except (ValueError,OSError) as exc:messagebox.showerror('BS2 Co-op',str(exc),parent=root);return
        running=True;status.set('Подождите… / Working…');install_btn.config(state='disabled');start_btn.config(state='disabled')
        def task():
            try:
                if action=='install':msg=install(game,role,update=True)
                else:run_plan(plan,password);msg='Игра завершена / Game closed'
                root.after(0,finish,msg,False)
            except Exception as exc:root.after(0,finish,str(exc),True)
        threading.Thread(target=task,daemon=True).start()
    install_btn=ttk.Button(buttons,text='Установить / Install or update',command=lambda:worker('install'));install_btn.pack(side='left',padx=(0,8))
    start_btn=ttk.Button(buttons,text='Играть / Play',command=lambda:worker('start'));start_btn.pack(side='left')
    ttk.Label(frame,textvariable=status,wraplength=660).grid(row=14,column=0,columnspan=3,sticky='w')
    def close():
        if running:messagebox.showinfo('BS2 Co-op','Сначала закрой окно игры. / Close the game window first.',parent=root)
        else:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);root.mainloop()

def main():
    try:
        if '--console' in sys.argv:console();return
        try:gui()
        except (ImportError,ModuleNotFoundError):console()
    except (ValueError,OSError,EOFError,KeyboardInterrupt) as exc:
        print('BS2 Co-op:',str(exc));return 1
    return 0
if __name__=='__main__':sys.exit(main())
