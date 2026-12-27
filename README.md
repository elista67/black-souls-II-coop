# Black Souls II Co-op — alpha

Unofficial experimental two-player cooperative mod for Black Souls II (Windows / RGSS3). **Developer preview, not a finished campaign or a supported public multiplayer service.**

[Russian instructions](README.ru.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md)

## What works in the tested build
- Two local real game clients, shared map movement and native combat interface; the guest controls a separate character.
- Shared reviewed story flags and events, native dialogues and mirrored choices; the host confirms story decisions.
- Independent random battle loot; separate inventory, gear and money; equal base battle rewards.
- 40 reviewed one-time map pickups: one player interacts, both receive the fixed reward and the object is consumed.
- Separate co-op checkpoints and reconnect support. Tested with all 1,150 item/weapon/armor IDs in the installed game.

**90 automated tests passed for the core.** A separate physical-PC multiplayer session, complete story/quest coverage and long-campaign stability are not verified. Do not use a valuable ordinary save. Both players must use the same release; protocol v2 is incompatible with older versions.

## Installation (advanced testers only)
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

## Launch
The examples use a private VPN or trusted LAN, **not Internet port forwarding**. Each player supplies the same session password (at least 12 characters). The protocol is not encrypted; use an encrypted private VPN for remote play and never expose the port publicly. Substitute your actual private host address and paths. No firewall rules are changed by the mod.

Host:
```powershell
python network/portable_session.py host --game "D:\Games\BS2-host" --work "D:\BS2-Coop-host" --address 192.168.1.50 --trusted-private-network
```
Guest:
```powershell
python network/portable_session.py guest --game "D:\Games\BS2-guest" --work "D:\BS2-Coop-guest" --address 192.168.1.50 --trusted-private-network
```

Click the loader diagnostic OK when shown. Begin from compatible test saves or new games. Guest: F8 enables host map following, F9 enables shared state. Host: F5 writes a separate cooperative checkpoint; `--resume-checkpoint <generation>` explicitly resumes one. Guest: `--reconnect` attempts to reconnect to a still-running host session. Never send or post your password or token files. Do not mix host and guest mods in a single copy.

The tested original archive SHA-256 is `7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b`; after the approved loader/order correction it is `cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182`. These fingerprints distinguish the compatible build, not a source for obtaining the game.

## Development / bug reports
Run `python -m unittest discover -s network/tests` with `network` on PYTHONPATH. Report mod version, role, map, reproducible steps and sanitized logs; no game files, personal data or tokens. Known limitations include untranslated UI, incomplete campaign events and local-only integrated tests. This is a fan-made project, not affiliated with the game developer or mod loader author. All game rights remain with their respective owners; the original game and loader are separate dependencies.
