import os
import re
import sys
from pathlib import Path

def get_revision_info(file_path):
    with open(file_path, 'r') as f:
        content = f.read()
        
    rev_match = re.search(r"revision(?:\s*:\s*\w+)?\s*=\s*['\"]([^'\"]+)['\"]", content)
    down_rev_match = re.search(r"down_revision(?:\s*:\s*Union\[[^\]]+\])?\s*=\s*['\"]([^'\"]+)['\"]", content)
    
    # Fallback for simple assignment if typed one fails (though regex above is specific)
    # Actually let's just make it more robust:
    if not rev_match:
         rev_match = re.search(r"^revision\s*=\s*['\"]([^'\"]+)['\"]", content, re.MULTILINE)
    if not down_rev_match:
         down_rev_match = re.search(r"^down_revision\s*=\s*['\"]([^'\"]+)['\"]", content, re.MULTILINE)
    
    revision = rev_match.group(1) if rev_match else None
    down_revision = down_rev_match.group(1) if down_rev_match else None
    
    return revision, down_revision

def check_chain(versions_dir):
    revisions = {}
    down_revisions = {}
    
    # Resolve absolute path to avoid confusion
    versions_path = Path(versions_dir).resolve()
    
    if not versions_path.exists():
        print(f"Error: Directory {versions_path} does not exist.")
        return

    files = [f for f in os.listdir(versions_path) if f.endswith('.py') and f != '__init__.py']
    
    print(f"Checking migrations in: {versions_path}")
    print(f"Found {len(files)} migration files.")
    
    for f in files:
        path = versions_path / f
        rev, down_rev = get_revision_info(path)
        
        if not rev:
            print(f"WARNING: Could not find revision in {f}")
            continue
            
        revisions[rev] = {'file': f, 'down_revision': down_rev}
        
    # Build the chain from None (Base) up to Head
    
    # 1. Find the base (down_revision is None)
    base_revs = [r for r, data in revisions.items() if data['down_revision'] is None]
    
    if len(base_revs) == 0:
        print("ERROR: No base revision found (no file with down_revision = None)")
        return
    if len(base_revs) > 1:
        print(f"ERROR: Multiple base revisions found: {base_revs}")
        return
        
    print(f"Base revision found: {base_revs[0]} ({revisions[base_revs[0]]['file']})")
    
    current_rev = base_revs[0]
    chain = [current_rev]
    visited = {current_rev}
    
    while True:
        # Find who points to current_rev
        next_revs = [r for r, data in revisions.items() if data['down_revision'] == current_rev]
        
        if len(next_revs) == 0:
            print(f"Head revision reached: {current_rev} ({revisions[current_rev]['file']})")
            break
        
        if len(next_revs) > 1:
            print(f"BRANCHING DETECTED at {current_rev}: Next revisions are {next_revs}")
            # Usually Alembic handles branching, but linear is expected here.
            # Let's just follow one for now or stop.
            print("Stopping trace due to branching.")
            break
            
        next_rev = next_revs[0]
        if next_rev in visited:
            print(f"CYCLE DETECTED: {next_rev} already visited!")
            break
            
        chain.append(next_rev)
        visited.add(next_rev)
        current_rev = next_rev

    print("-" * 30)
    print("Chain Verification:")
    if len(chain) == len(revisions):
        print("✅ SUCCESS: All files are linked in a single chain.")
    else:
        print(f"❌ ERROR: Chain broken. Found {len(chain)} linked revisions out of {len(revisions)} total files.")
        all_revs_set = set(revisions.keys())
        linked_revs_set = set(chain)
        orphans = all_revs_set - linked_revs_set
        print(f"Orphaned revisions (not in the main chain starting from base):")
        for orphan in orphans:
             print(f"  - {orphan} (down_revision: {revisions[orphan]['down_revision']}) in file {revisions[orphan]['file']}")

if __name__ == "__main__":
    # Assuming this script is at zijin-backend/scripts/db/
    # And versions are at zijin-backend/alembic/versions
    # Path relative to script: ../../alembic/versions
    
    current_dir = Path(__file__).parent
    
    # Try multiple common locations for robustness
    possible_paths = [
        current_dir / "../../alembic/versions",  # When in scripts/db
        current_dir / "../alembic/versions",     # When in scripts/
        current_dir / "zijin-backend/alembic/versions", # When in root
    ]
    
    target_path = None
    for p in possible_paths:
        if p.resolve().exists():
            target_path = p
            break
            
    if target_path:
        check_chain(target_path)
    else:
        print("Could not find alembic/versions directory.")
        # Fallback to hardcoded argument if needed
        if len(sys.argv) > 1:
            check_chain(sys.argv[1])

