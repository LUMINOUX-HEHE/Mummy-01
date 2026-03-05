#!/usr/bin/env python3
"""Run interactive tester for enterprise-pm project - with auto server management and fixer"""

import sys
import subprocess
import time
import json
from pathlib import Path

# Add brain to path for proper package imports
brain_path = Path(__file__).parent
sys.path.insert(0, str(brain_path))

print('[TESTER] Starting up...')

def run_command(cmd, cwd, description, timeout=120):
    """Run a command and return success status."""
    print(f'[TESTER] {description}...')
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        if result.returncode == 0:
            print(f'[TESTER] ✓ {description} completed')
            return True, result.stdout
        else:
            print(f'[TESTER] ✗ {description} failed: {result.stderr[:300]}')
            return False, result.stderr
    except subprocess.TimeoutExpired:
        print(f'[TESTER] ✗ {description} timed out')
        return False, "Timeout"
    except Exception as e:
        print(f'[TESTER] ✗ {description} error: {e}')
        return False, str(e)

def try_start_backend_with_fix(backend_path, max_attempts=3):
    """Try to start backend, use fixer if it fails."""
    from mummy.ai_interface import get_ai_interface
    from mummy.core.codebase_fixer import CodebaseFixer
    
    for attempt in range(max_attempts):
        print(f'\n[TESTER] ═══ BACKEND START ATTEMPT {attempt + 1}/{max_attempts} ═══')
        
        # Check if already running
        try:
            import urllib.request
            urllib.request.urlopen('http://localhost:3000/', timeout=2)
            print('[TESTER] ✓ Backend already running')
            return True, None
        except:
            pass
        
        # Try npm install first
        if not (backend_path / 'node_modules').exists():
            success, _ = run_command('npm install', backend_path, 'Installing backend dependencies', timeout=180)
            if not success:
                print('[TESTER] ✗ npm install failed')
        
        # === TRY TO BUILD FIRST ===
        print('[TESTER] Building backend...')
        build_success, build_output = run_command('npm run build', backend_path, 'Building backend', timeout=120)
        
        if not build_success:
            print(f'[TESTER] ✗ Backend build failed')
            print(f'[TESTER] 🔧 Asking CodebaseFixer to fix backend build errors...')
            
            try:
                ai_interface = get_ai_interface()
                fixer = CodebaseFixer(
                    project_root=Path('projects/enterprise-pm'),
                    ai_interface=ai_interface,
                    max_tool_rounds=50,  # More rounds for complex build errors
                )
                
                # Truncate error output if too long
                error_desc = f"Backend TypeScript build failed with errors:\n{build_output[:3000]}"
                
                fix_result = fixer.fix_issue(
                    issue_description=error_desc,
                    route="/"
                )
                
                if fix_result.success:
                    print(f'[TESTER] ✓ Fixer applied fixes: {fix_result.files_modified}')
                    # Try build again
                    build_success, build_output = run_command('npm run build', backend_path, 'Rebuilding backend', timeout=120)
                    if not build_success:
                        print(f'[TESTER] ✗ Build still failing after fix')
                        continue  # Try next attempt
                else:
                    print(f'[TESTER] ✗ Fixer could not fix: {fix_result.error or "Unknown"}')
                    continue  # Try next attempt
                    
            except Exception as e:
                print(f'[TESTER] ✗ Fixer error: {e}')
                import traceback
                traceback.print_exc()
                continue
        
        # Try to start
        print('[TESTER] Starting backend server...')
        try:
            process = subprocess.Popen(
                'npm start',
                cwd=backend_path,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True
            )
            
            # Wait for server
            import urllib.request
            start_time = time.time()
            
            while time.time() - start_time < 30:
                if process.poll() is not None and process.poll() != 0:
                    stdout, _ = process.communicate()
                    error_output = stdout[-2000:] if stdout else "No output"
                    print(f'[TESTER] ✗ Backend crashed on startup')
                    print(f'[TESTER] Error: {error_output[-500:]}')
                    
                    # TRIGGER FIXER
                    print(f'[TESTER] 🔧 Asking CodebaseFixer to fix backend startup issue...')
                    try:
                        ai_interface = get_ai_interface()
                        fixer = CodebaseFixer(
                            project_root=Path('projects/enterprise-pm'),
                            ai_interface=ai_interface,
                            max_tool_rounds=20,
                        )
                        
                        fix_result = fixer.fix_issue(
                            issue_description=f"Backend crashed on startup with error:\n{error_output}",
                            route="/"
                        )
                        
                        if fix_result.success:
                            print(f'[TESTER] ✓ Fixer applied fixes: {fix_result.files_modified}')
                            break  # Try again
                        else:
                            print(f'[TESTER] ✗ Fixer could not fix: {fix_result.error or "Unknown"}')
                            return False, None
                            
                    except Exception as e:
                        print(f'[TESTER] ✗ Fixer error: {e}')
                        import traceback
                        traceback.print_exc()
                        return False, None
                
                # Try to connect
                try:
                    urllib.request.urlopen('http://localhost:3000/', timeout=1)
                    print(f'[TESTER] ✓ Backend is ready (PID: {process.pid})')
                    return True, process
                except:
                    time.sleep(0.5)
            
            if time.time() - start_time >= 30:
                print(f'[TESTER] ⚠ Backend startup timed out')
                return True, process
                
        except Exception as e:
            print(f'[TESTER] ✗ Failed to start backend: {e}')
            import traceback
            traceback.print_exc()
    
    return False, None

def start_frontend(frontend_path):
    """Start frontend dev server."""
    print('[TESTER] Starting Frontend Dev Server...')
    try:
        process = subprocess.Popen(
            'npm run dev',
            cwd=frontend_path,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        
        # Wait for server
        import urllib.request
        start_time = time.time()
        
        while time.time() - start_time < 30:
            if process.poll() is not None and process.poll() != 0:
                stdout, _ = process.communicate()
                print(f'[TESTER] ✗ Frontend crashed: {stdout[-500:]}')
                return None
            
            try:
                urllib.request.urlopen('http://localhost:5173/', timeout=1)
                print(f'[TESTER] ✓ Frontend is ready (PID: {process.pid})')
                return process
            except:
                time.sleep(0.5)
        
        print(f'[TESTER] ⚠ Frontend startup timed out')
        return process
        
    except Exception as e:
        print(f'[TESTER] ✗ Failed to start frontend: {e}')
        return None

def main():
    # Paths
    project_path = Path('projects/enterprise-pm')
    frontend_path = project_path / 'frontend'
    backend_path = project_path / 'backend'
    
    print(f'[TESTER] Project: {project_path.absolute()}')
    
    # Check if this is a fullstack project
    is_fullstack = backend_path.exists()
    print(f'[TESTER] Fullstack project: {is_fullstack}')
    
    frontend_process = None
    backend_process = None
    
    try:
        # === FRONTEND SETUP ===
        if not (frontend_path / 'node_modules').exists():
            run_command('npm install', frontend_path, 'Installing frontend dependencies', timeout=180)
        
        # === BUILD FRONTEND ===
        run_command('npm run build', frontend_path, 'Building frontend', timeout=120)
        
        # === START BACKEND (with fix loop) ===
        if is_fullstack:
            success, backend_process = try_start_backend_with_fix(backend_path, max_attempts=3)
            if success and backend_process:
                is_fullstack = True
                time.sleep(2)
            else:
                print('[TESTER] ⚠ Backend could not be started, continuing frontend-only')
                is_fullstack = False
        
        # === START FRONTEND ===
        frontend_process = start_frontend(frontend_path)
        
        if not frontend_process:
            print('[TESTER] ✗ Failed to start frontend')
            return 1
        
        time.sleep(3)  # Give frontend time to fully start
        
        # === RUN TESTS ===
        print('[TESTER] Starting interactive testing...')
        print('='*60)
        
        try:
            from mummy.workflow_manager import WorkflowManager
            
            wm = WorkflowManager(project_path)
            print('[TESTER] WorkflowManager initialized')
            
            # Server info
            server_info = {
                'project_type': 'fullstack' if is_fullstack else 'frontend',
                'frontend_url': 'http://localhost:5173',
                'backend_url': 'http://localhost:3000' if is_fullstack else None,
                'frontend_running': True,
                'backend_running': is_fullstack,
                'servers': {
                    'frontend': {'pid': frontend_process.pid},
                    'backend': {'pid': backend_process.pid} if backend_process else None
                },
                'success': True
            }
            
            run_results = {
                'frontend_url': 'http://localhost:5173',
                'backend_url': 'http://localhost:3000' if is_fullstack else None,
                'frontend_pid': frontend_process.pid,
                'backend_pid': backend_process.pid if backend_process else None
            }
            
            # Execute interactive testing
            result = wm._execute_interactive_testing(server_info, run_results)
            
            print('='*60)
            print('[TESTER] Testing completed')
            print(f'[TESTER] Summary: {result.get("summary", {})}')
            
        except Exception as e:
            print(f'[TESTER] Error during testing: {e}')
            import traceback
            traceback.print_exc()
            return 1
        
    finally:
        # Cleanup
        print('[TESTER] Cleaning up servers...')
        if frontend_process:
            frontend_process.terminate()
            try:
                frontend_process.wait(timeout=5)
            except:
                frontend_process.kill()
        if backend_process:
            backend_process.terminate()
            try:
                backend_process.wait(timeout=5)
            except:
                backend_process.kill()
        print('[TESTER] Cleanup complete')
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
