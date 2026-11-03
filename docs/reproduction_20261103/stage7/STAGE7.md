# Stage 7: organization and verification

Moved **93 paths** with git mv. Root research reports are under docs/reports; tools are grouped into probes, reports and campaigns with historical tools in the campaigns archive. No module moved under kars. The exact-hash script scan found 0 duplicate groups, so no duplicate script was deleted. The move list and affected link/command paths are recorded in moves_applied.json. Tool purpose and command headers were refreshed for 84 files.

The reproduction index points to every current stage, the parameter inventory and published comparison. Checked 39 local links in the main and moved reports; 0 broken. Research caches are ignored and regenerated with `python tools/probes/build_research_cache.py`. The separate browser motion-primitive asset stays bundled to preserve the city demo.

Native city smoke, seed 1211: 20 ego samples before and after. Maximum timestamp/x/y/speed deltas: `{'timestamp': 0.0, 'x': 0.0, 'y': 0.0, 'speed': 0.0}`. The pre-existing user map edit, launcher, setup script and original research ZIP are byte-for-byte unchanged. This is a headless native city smoke, not a browser performance test.

The pinned pre-move and post-move full suites passed. Post-move Python count: **269**, failures 0; JavaScript result is in javascript.txt. The workspace reproduction smoke passed. The bundled source-hashed NGSIM initial snapshot contains only initial records; later traffic is modeled, never replayed.

Build the team archive and verify a fresh extraction with:

```powershell
python tools/campaigns/package_for_team.py
```

The build checks ZIP integrity, runs the unpacked `tools/reproduce.py --smoke` and checks portable scene-spec generation. The artifact and verification JSON live beside this report in the main workspace. The archive contains committed files, not local raw runs, the raw NGSIM CSV, the licensed paper, caches or the venv.

Final archive verification: **passed**, 809 entries, source commit `b93f94432dd889ca278e4ef5bef09b86a31dce4f`, SHA-256 `9e1650712ce886c71c0d1d95b6ee8f1c89caf657b12f9c16d7d130994229dafe`. Both the fresh-unpack native smoke and portable scene generation exited successfully. Earlier Windows long-path failures and their fixes are retained in the ledger.
