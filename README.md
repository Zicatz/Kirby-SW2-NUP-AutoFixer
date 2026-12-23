# Kirby and the Forgotten Land – Switch 2 Edition + Star-Crossed World Auto-Fixer (GUI)

A lightweight, bilingual (EN/FR) open-source Windows GUI tool that automatically repairs and rebuilds the **Kirby and the Forgotten Land – Switch 2 Edition + Star-Crossed World** `.nup` container so it runs smoothly without freezes or infinite loading screens in **NX2-Flow / Game Loader**.

### What this tool does automatically:
1. **Fixes the Base RomFS Directory Index:** Patches the broken `0 -> 14` child count entry in the TOC header and recalculates its SHA-256 hash.
2. **Fixes the DLC Title ID & Missing Village File:** Extracts both `base` and `addon` packages, maps the DLC to `04004D300C5AF001`, and automatically injects the missing `MeteorArea.bfres.cmp` file into `Town/Town/Step01/` (fixing the Waddle Dee Town / save loading freeze).
3. **Rebuilds in Uncompressed RAW Mode:** Repacks the full 16.2 GB container without Zstd compression using the official `nup` tool, preventing memory exhaustion and frame pacing/speed glitches during area transitions.
4. **Live Dual Progress Bars & Cancel Support:** Displays real-time step & global progress (in GB), total ETA, and safely cleans up temporary files if cancelled.

### Recommended `game.cfg` settings (`sdmc:/nx2-flow/04004d300c5ae001/game.cfg`):
```ini
self=off
start=loader
memory=9200
room=128
```

### Trust & Transparency:
* **100% Open Source:** The full Python source code (`Kirby_SW2_AutoFixer_GUI.py`) is available right here in this repository. You can either run the `.py` script directly with Python 3 (`pip install nup zstandard`) or download the standalone pre-compiled Windows executable (`Kirby_SW2_AutoFixer_GUI.exe`)
