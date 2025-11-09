"""
Cleanup script to remove unused files
Removes __pycache__, .pyc files, and other temporary files
"""
import os
import shutil
from pathlib import Path

def cleanup_files():
    """Remove all unused files"""
    base_dir = Path(__file__).parent
    
    # Files and directories to remove
    patterns_to_remove = [
        '__pycache__',
        '*.pyc',
        '*.pyo',
        '*.pyd',
        '.DS_Store',
        '*.swp',
        '*.swo',
        '*~',
        '.pytest_cache',
        '.mypy_cache',
        '.coverage',
        'htmlcov',
        '*.egg-info',
        'dist',
        'build'
    ]
    
    removed_count = 0
    removed_size = 0
    
    print("="*60)
    print("Cleaning Up Unused Files...")
    print("="*60)
    
    # Don't clean venv - it's needed
    excluded_dirs = {'venv', '.git', '__pycache__'}
    
    def should_skip(path):
        """Check if path should be skipped"""
        parts = path.parts
        if 'venv' in parts:
            return True
        if '.git' in parts:
            return True
        return False
    
    # Remove __pycache__ directories
    print("\n1. Removing __pycache__ directories...")
    for pycache_dir in base_dir.rglob('__pycache__'):
        if should_skip(pycache_dir):
            continue
        try:
            size = sum(f.stat().st_size for f in pycache_dir.rglob('*') if f.is_file())
            shutil.rmtree(pycache_dir)
            removed_count += 1
            removed_size += size
            print(f"   ✓ Removed: {pycache_dir.relative_to(base_dir)}")
        except Exception as e:
            print(f"   ✗ Error removing {pycache_dir}: {e}")
    
    # Remove .pyc, .pyo, .pyd files
    print("\n2. Removing .pyc, .pyo, .pyd files...")
    for pattern in ['*.pyc', '*.pyo', '*.pyd']:
        for file_path in base_dir.rglob(pattern):
            if should_skip(file_path):
                continue
            try:
                size = file_path.stat().st_size
                file_path.unlink()
                removed_count += 1
                removed_size += size
                print(f"   ✓ Removed: {file_path.relative_to(base_dir)}")
            except Exception as e:
                print(f"   ✗ Error removing {file_path}: {e}")
    
    # Remove .DS_Store files (macOS)
    print("\n3. Removing .DS_Store files...")
    for ds_store in base_dir.rglob('.DS_Store'):
        if should_skip(ds_store):
            continue
        try:
            size = ds_store.stat().st_size
            ds_store.unlink()
            removed_count += 1
            removed_size += size
            print(f"   ✓ Removed: {ds_store.relative_to(base_dir)}")
        except Exception as e:
            print(f"   ✗ Error removing {ds_store}: {e}")
    
    # Remove swap files
    print("\n4. Removing swap files...")
    for pattern in ['*.swp', '*.swo', '*~']:
        for file_path in base_dir.rglob(pattern):
            if should_skip(file_path):
                continue
            try:
                size = file_path.stat().st_size
                file_path.unlink()
                removed_count += 1
                removed_size += size
                print(f"   ✓ Removed: {file_path.relative_to(base_dir)}")
            except Exception as e:
                print(f"   ✗ Error removing {file_path}: {e}")
    
    # Remove cache directories
    print("\n5. Removing cache directories...")
    cache_dirs = ['.pytest_cache', '.mypy_cache', 'htmlcov', '.coverage']
    for cache_dir_name in cache_dirs:
        cache_dir = base_dir / cache_dir_name
        if cache_dir.exists() and cache_dir.is_dir():
            try:
                size = sum(f.stat().st_size for f in cache_dir.rglob('*') if f.is_file())
                shutil.rmtree(cache_dir)
                removed_count += 1
                removed_size += size
                print(f"   ✓ Removed: {cache_dir_name}/")
            except Exception as e:
                print(f"   ✗ Error removing {cache_dir}: {e}")
    
    # Remove build/dist directories (if empty or not needed)
    print("\n6. Removing build artifacts...")
    for build_dir_name in ['dist', 'build']:
        build_dir = base_dir / build_dir_name
        if build_dir.exists() and build_dir.is_dir():
            try:
                size = sum(f.stat().st_size for f in build_dir.rglob('*') if f.is_file())
                shutil.rmtree(build_dir)
                removed_count += 1
                removed_size += size
                print(f"   ✓ Removed: {build_dir_name}/")
            except Exception as e:
                print(f"   ✗ Error removing {build_dir}: {e}")
    
    # Remove .egg-info directories
    print("\n7. Removing .egg-info directories...")
    for egg_info in base_dir.rglob('*.egg-info'):
        if should_skip(egg_info):
            continue
        try:
            if egg_info.is_dir():
                size = sum(f.stat().st_size for f in egg_info.rglob('*') if f.is_file())
                shutil.rmtree(egg_info)
            else:
                size = egg_info.stat().st_size
                egg_info.unlink()
            removed_count += 1
            removed_size += size
            print(f"   ✓ Removed: {egg_info.relative_to(base_dir)}")
        except Exception as e:
            print(f"   ✗ Error removing {egg_info}: {e}")
    
    print("\n" + "="*60)
    print("✓ Cleanup Complete!")
    print("="*60)
    print(f"\nRemoved: {removed_count} files/directories")
    print(f"Freed: {removed_size / 1024 / 1024:.2f} MB")
    print("\nNote: venv directory was preserved (needed for app to run)")

if __name__ == '__main__':
    cleanup_files()

