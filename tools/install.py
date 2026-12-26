#!/usr/bin/env python3
"""Install one self-contained Skill. No downloads, telemetry, profile edits or history access."""
import argparse,os,shutil,sys,tempfile
from pathlib import Path

SKILL=Path(__file__).resolve().parents[1]/'skills'/'ai-yearbook'

def roots():
    home=Path.home()
    return {
        'codex':home/'.agents/skills',
        'claude':Path(os.environ.get('CLAUDE_CONFIG_DIR') or home/'.claude')/'skills',
        'opencode':Path(os.environ.get('XDG_CONFIG_HOME') or home/'.config')/'opencode/skills',
        'dsh':Path(os.environ.get('DSH_HOME') or home/'.dsh')/'skills',
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--target',choices=sorted(roots()))
    group.add_argument('--into',type=Path,help='custom parent skills directory')
    parser.add_argument('--dry-run',action='store_true')
    a=parser.parse_args()
    parent=(a.into or roots()[a.target]).expanduser().resolve()
    dst=parent/SKILL.name
    if SKILL==parent or SKILL in parent.parents:parser.error('Choose a directory outside the source skill.')
    print(f'{SKILL} -> {dst}')
    if dst.is_symlink() or dst.exists():
        parser.error('Destination already exists. Keep it or move it aside before reinstalling.')
    if not (SKILL/'SKILL.md').is_file():parser.error('Missing source SKILL.md.')
    if a.dry_run:return
    parent.mkdir(parents=True,exist_ok=True)
    from package import files
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        staged=Path(temp)/SKILL.name
        for path in files():
            target=staged/path.relative_to(SKILL)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,target)
        if dst.is_symlink() or dst.exists():parser.error('Destination changed during installation.')
        staged.rename(dst)
    print('Installed ai-yearbook. Start a fresh agent session to discover it.')

if __name__=='__main__':main()
