# orig/

Put your own dump of the game here. ROMs are never committed (see `.gitignore`).

| Region | File | SHA-1 |
| --- | --- | --- |
| Europe (`BYYP`) | `orig/baserom_eur.nds` | `7617788d197ffd45d2ab2bb6deadbf0f9874e2fa` |

Check it with:

```sh
python tools/rom_info.py orig/baserom_eur.nds
```

`tools/configure.py` refuses to continue if the hash does not match. Fix the dump, never the check.
