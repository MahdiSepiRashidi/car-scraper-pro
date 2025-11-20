#!/usr/bin/env python3
"""
Health Check Script for Boomdeal Production Server
Checks Docker containers, system resources, and API endpoints
"""

import subprocess
import sys
import json
from typing import Dict, List, Tuple


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


def run_ssh_command(command: str) -> Tuple[int, str]:
    """Execute command on remote server via SSH"""
    full_cmd = f'ssh -p 2222 root@54.38.212.94 "{command}"'
    result = subprocess.run(full_cmd, shell=True, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def check_containers() -> Dict:
    """Check Docker container status"""
    print(f"\n{Colors.BOLD}=== Docker Containers ==={Colors.RESET}")

    cmd = "docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'"
    exit_code, output = run_ssh_command(cmd)

    if exit_code == 0:
        print(output)

        # Check for unhealthy containers
        unhealthy = [line for line in output.split('\n') if 'unhealthy' in line.lower()]
        healthy_count = len([line for line in output.split('\n') if 'Up' in line])

        return {
            'status': 'warning' if unhealthy else 'ok',
            'healthy_count': healthy_count,
            'unhealthy': unhealthy
        }
    else:
        print(f"{Colors.RED}Failed to check containers{Colors.RESET}")
        return {'status': 'error', 'message': output}


def check_system_resources() -> Dict:
    """Check memory and disk usage"""
    print(f"\n{Colors.BOLD}=== System Resources ==={Colors.RESET}")

    # Memory
    _, mem_output = run_ssh_command("free -h | grep Mem")
    print(f"Memory: {mem_output.strip()}")

    # Disk
    _, disk_output = run_ssh_command("df -h / | tail -1")
    print(f"Disk:   {disk_output.strip()}")

    # Parse disk usage percentage
    try:
        disk_percent = int(disk_output.split()[4].rstrip('%'))
        mem_parts = mem_output.split()

        return {
            'status': 'warning' if disk_percent > 80 else 'ok',
            'disk_percent': disk_percent,
            'memory': {
                'total': mem_parts[1],
                'used': mem_parts[2],
                'available': mem_parts[6]
            }
        }
    except Exception as e:
        return {'status': 'error', 'message': str(e)}


def check_hung_processes() -> Dict:
    """Check for hung Docker/SSH processes"""
    print(f"\n{Colors.BOLD}=== Hung Processes ==={Colors.RESET}")

    _, output = run_ssh_command(
        "ps aux | grep -E 'ssh|docker-compose|docker build' | grep -v grep | wc -l"
    )

    count = int(output.strip())
    print(f"Found {count} Docker/SSH processes")

    if count > 5:
        print(f"{Colors.YELLOW}Warning: {count} processes running{Colors.RESET}")
        return {'status': 'warning', 'count': count}

    return {'status': 'ok', 'count': count}


def cleanup_hung_processes() -> bool:
    """Kill hung Docker build processes"""
    print(f"\n{Colors.BOLD}=== Cleaning Up Hung Processes ==={Colors.RESET}")

    commands = [
        "pkill -f 'docker-compose build'",
        "pkill -f 'docker-compose.*--build'"
    ]

    for cmd in commands:
        run_ssh_command(cmd)

    print(f"{Colors.GREEN}Cleanup completed{Colors.RESET}")
    return True


def check_api_health() -> Dict:
    """Test API endpoints"""
    print(f"\n{Colors.BOLD}=== API Health ==={Colors.RESET}")

    endpoints = [
        ('Wizard API', 'http://localhost/api/v1/landing/wizard/makes?role=buyer'),
        ('Root', 'http://localhost/'),
    ]

    results = {}
    for name, url in endpoints:
        cmd = f"curl -s -o /dev/null -w '%{{http_code}}' {url}"
        _, output = run_ssh_command(cmd)

        status_code = output.strip()
        is_ok = status_code.startswith('2') or status_code.startswith('3')

        color = Colors.GREEN if is_ok else Colors.RED
        print(f"{name:15} {color}HTTP {status_code}{Colors.RESET}")

        results[name] = {
            'status': 'ok' if is_ok else 'error',
            'status_code': status_code
        }

    return results


def main():
    """Run all health checks"""
    print(f"{Colors.BOLD}{Colors.BLUE}")
    print("=" * 60)
    print("  Boomdeal Production Server Health Check")
    print("=" * 60)
    print(f"{Colors.RESET}")

    # Run checks
    container_status = check_containers()
    resource_status = check_system_resources()
    process_status = check_hung_processes()

    # Cleanup if needed
    if process_status.get('count', 0) > 5:
        cleanup_hung_processes()

    # Check API
    api_status = check_api_health()

    # Summary
    print(f"\n{Colors.BOLD}=== Summary ==={Colors.RESET}")

    all_ok = (
        container_status.get('status') == 'ok' and
        resource_status.get('status') == 'ok' and
        all(v.get('status') == 'ok' for v in api_status.values())
    )

    if all_ok:
        print(f"{Colors.GREEN}{Colors.BOLD}✓ All checks passed{Colors.RESET}")
        return 0
    else:
        print(f"{Colors.YELLOW}{Colors.BOLD}⚠ Some checks failed or have warnings{Colors.RESET}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
