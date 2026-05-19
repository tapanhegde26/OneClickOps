#!/usr/bin/env python3
"""
SSM Platform - Command Line Interface
Phase 4: Platform Engineering

Self-service CLI for infrastructure management.

Author: Platform Engineering Team
Date: 2024
"""

import argparse
import json
import os
import sys
import time
from typing import Optional
import requests
from datetime import datetime


class SSMClient:
    """SSM Platform API Client"""
    
    def __init__(self, base_url: str, token: Optional[str] = None):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.session = requests.Session()
        if token:
            self.session.headers['Authorization'] = f'Bearer {token}'
        self.session.headers['Content-Type'] = 'application/json'
    
    def login(self, username: str, password: str) -> dict:
        """Login and get token"""
        response = self.session.post(
            f'{self.base_url}/api/v1/auth/login',
            json={'username': username, 'password': password}
        )
        response.raise_for_status()
        data = response.json()
        self.token = data['access_token']
        self.session.headers['Authorization'] = f'Bearer {self.token}'
        return data
    
    def create_infrastructure(self, **kwargs) -> dict:
        """Create infrastructure"""
        response = self.session.post(
            f'{self.base_url}/api/v1/infrastructure',
            json=kwargs
        )
        response.raise_for_status()
        return response.json()
    
    def list_infrastructure(self, **filters) -> dict:
        """List infrastructure"""
        response = self.session.get(
            f'{self.base_url}/api/v1/infrastructure',
            params=filters
        )
        response.raise_for_status()
        return response.json()
    
    def get_infrastructure(self, infra_id: str) -> dict:
        """Get infrastructure details"""
        response = self.session.get(
            f'{self.base_url}/api/v1/infrastructure/{infra_id}'
        )
        response.raise_for_status()
        return response.json()
    
    def delete_infrastructure(self, infra_id: str, force: bool = False) -> dict:
        """Delete infrastructure"""
        response = self.session.delete(
            f'{self.base_url}/api/v1/infrastructure/{infra_id}',
            json={'force': force}
        )
        response.raise_for_status()
        return response.json()
    
    def get_task(self, task_id: str) -> dict:
        """Get task status"""
        response = self.session.get(
            f'{self.base_url}/api/v1/tasks/{task_id}'
        )
        response.raise_for_status()
        return response.json()
    
    def list_providers(self) -> dict:
        """List cloud providers"""
        response = self.session.get(
            f'{self.base_url}/api/v1/infrastructure/providers'
        )
        response.raise_for_status()
        return response.json()
    
    def estimate_cost(self, **kwargs) -> dict:
        """Estimate infrastructure cost"""
        response = self.session.get(
            f'{self.base_url}/api/v1/infrastructure/cost-estimate',
            params=kwargs
        )
        response.raise_for_status()
        return response.json()
    
    def list_templates(self) -> dict:
        """List environment templates"""
        response = self.session.get(
            f'{self.base_url}/api/v1/catalog/templates'
        )
        response.raise_for_status()
        return response.json()


def print_json(data: dict, indent: int = 2):
    """Pretty print JSON"""
    print(json.dumps(data, indent=indent, default=str))


def print_table(headers: list, rows: list):
    """Print data as table"""
    if not rows:
        print("No data")
        return
    
    # Calculate column widths
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    
    # Print header
    header_line = " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print(header_line)
    print("-" * len(header_line))
    
    # Print rows
    for row in rows:
        print(" | ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row)))


def wait_for_task(client: SSMClient, task_id: str, timeout: int = 1800):
    """Wait for task to complete"""
    start = time.time()
    last_progress = -1
    
    while time.time() - start < timeout:
        task = client.get_task(task_id)
        status = task.get('status', 'unknown')
        progress = task.get('progress', 0)
        current_step = task.get('current_step', '')
        
        if progress != last_progress:
            print(f"\r[{progress:3d}%] {current_step}", end='', flush=True)
            last_progress = progress
        
        if status in ['success', 'SUCCESS']:
            print(f"\n✓ Task completed successfully")
            return task
        elif status in ['failure', 'FAILURE']:
            print(f"\n✗ Task failed: {task.get('error_message', 'Unknown error')}")
            return task
        
        time.sleep(5)
    
    print(f"\n⚠ Timeout waiting for task")
    return None


def cmd_login(args, client: SSMClient):
    """Login command"""
    username = args.username or input("Username: ")
    password = args.password or input("Password: ")
    
    try:
        result = client.login(username, password)
        print(f"✓ Logged in as {result['user']['name']}")
        print(f"  Token: {result['access_token'][:20]}...")
        
        # Save token to config
        config_dir = os.path.expanduser("~/.ssm")
        os.makedirs(config_dir, exist_ok=True)
        with open(os.path.join(config_dir, "token"), "w") as f:
            f.write(result['access_token'])
        print(f"  Token saved to ~/.ssm/token")
        
    except requests.HTTPError as e:
        print(f"✗ Login failed: {e.response.text}")
        sys.exit(1)


def cmd_create(args, client: SSMClient):
    """Create infrastructure command"""
    params = {
        'cloud_provider': args.provider,
        'customer_name': args.customer,
        'environment_name': args.environment,
        'environment_type': args.type,
        'environment_size': args.size,
    }
    
    if args.region:
        params['region'] = args.region
    if args.ttl:
        params['ttl_hours'] = args.ttl
    if args.kubernetes_version:
        params['kubernetes_version'] = args.kubernetes_version
    
    try:
        result = client.create_infrastructure(**params)
        print(f"✓ Infrastructure creation queued")
        print(f"  Request ID: {result['request_id']}")
        print(f"  Task ID: {result['task_id']}")
        
        if args.wait:
            print("\nWaiting for completion...")
            wait_for_task(client, result['task_id'])
        else:
            print(f"\nTrack progress: ssm task {result['task_id']}")
            
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def cmd_list(args, client: SSMClient):
    """List infrastructure command"""
    try:
        result = client.list_infrastructure(
            cloud_provider=args.provider,
            customer_name=args.customer,
            page=args.page,
            page_size=args.limit
        )
        
        if args.json:
            print_json(result)
        else:
            headers = ["ID", "Customer", "Environment", "Provider", "Status", "Created"]
            rows = []
            for item in result.get('items', []):
                rows.append([
                    item['id'][:8],
                    item['customer_name'],
                    item['environment_name'],
                    item['cloud_provider'],
                    item['status'],
                    item['created_at'][:10]
                ])
            print_table(headers, rows)
            print(f"\nTotal: {result.get('total', 0)}")
            
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def cmd_delete(args, client: SSMClient):
    """Delete infrastructure command"""
    if not args.yes:
        confirm = input(f"Delete infrastructure {args.id}? [y/N]: ")
        if confirm.lower() != 'y':
            print("Cancelled")
            return
    
    try:
        result = client.delete_infrastructure(args.id, force=args.force)
        print(f"✓ Deletion queued")
        print(f"  Task ID: {result['task_id']}")
        
        if args.wait:
            print("\nWaiting for completion...")
            wait_for_task(client, result['task_id'])
            
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def cmd_task(args, client: SSMClient):
    """Get task status command"""
    try:
        if args.wait:
            result = wait_for_task(client, args.id)
        else:
            result = client.get_task(args.id)
        
        if args.json:
            print_json(result)
        else:
            print(f"Task: {result['task_id']}")
            print(f"Status: {result['status']}")
            print(f"Progress: {result.get('progress', 0)}%")
            print(f"Current Step: {result.get('current_step', 'N/A')}")
            
            if result.get('steps_completed'):
                print(f"\nCompleted Steps:")
                for step in result['steps_completed']:
                    print(f"  ✓ {step}")
            
            if result.get('error_message'):
                print(f"\nError: {result['error_message']}")
                
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def cmd_providers(args, client: SSMClient):
    """List providers command"""
    try:
        result = client.list_providers()
        
        if args.json:
            print_json(result)
        else:
            for provider in result.get('providers', []):
                print(f"\n{provider['display_name']}")
                print(f"  Regions: {', '.join(provider['supported_regions'][:5])}...")
                print(f"  K8s Versions: {', '.join(provider['supported_kubernetes_versions'])}")
                
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def cmd_cost(args, client: SSMClient):
    """Estimate cost command"""
    try:
        result = client.estimate_cost(
            cloud_provider=args.provider,
            environment_size=args.size,
            node_count=args.nodes,
            enable_database=args.database,
            database_size=args.db_size
        )
        
        if args.json:
            print_json(result)
        else:
            print(f"\nCost Estimate for {args.provider.upper()}")
            print("=" * 40)
            
            breakdown = result.get('breakdown', {})
            for key, value in breakdown.items():
                print(f"  {key.replace('_', ' ').title()}: ${value:.2f}")
            
            print("-" * 40)
            print(f"  Total (monthly): ${result['total']:.2f}")
            
            if result.get('notes'):
                print(f"\nNotes:")
                for note in result['notes']:
                    print(f"  • {note}")
                    
    except requests.HTTPError as e:
        print(f"✗ Failed: {e.response.text}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        prog='ssm',
        description='SSM Platform CLI - Self-service infrastructure management'
    )
    parser.add_argument('--url', default=os.getenv('SSM_API_URL', 'http://localhost:8022'),
                       help='SSM API URL')
    parser.add_argument('--token', default=os.getenv('SSM_TOKEN'),
                       help='Authentication token')
    parser.add_argument('--json', action='store_true', help='Output as JSON')
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Login command
    login_parser = subparsers.add_parser('login', help='Login to SSM Platform')
    login_parser.add_argument('-u', '--username', help='Username')
    login_parser.add_argument('-p', '--password', help='Password')
    
    # Create command
    create_parser = subparsers.add_parser('create', help='Create infrastructure')
    create_parser.add_argument('-c', '--customer', required=True, help='Customer name')
    create_parser.add_argument('-e', '--environment', required=True, help='Environment name')
    create_parser.add_argument('-p', '--provider', default='aws', 
                              choices=['aws', 'azure', 'gcp'], help='Cloud provider')
    create_parser.add_argument('-t', '--type', default='dev',
                              choices=['dev', 'qa', 'stage', 'uat'], help='Environment type')
    create_parser.add_argument('-s', '--size', default='small',
                              choices=['small', 'medium', 'large'], help='Environment size')
    create_parser.add_argument('-r', '--region', help='Cloud region')
    create_parser.add_argument('--ttl', type=int, help='TTL in hours')
    create_parser.add_argument('--kubernetes-version', help='Kubernetes version')
    create_parser.add_argument('-w', '--wait', action='store_true', help='Wait for completion')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List infrastructure')
    list_parser.add_argument('-p', '--provider', help='Filter by provider')
    list_parser.add_argument('-c', '--customer', help='Filter by customer')
    list_parser.add_argument('--page', type=int, default=1, help='Page number')
    list_parser.add_argument('--limit', type=int, default=20, help='Items per page')
    
    # Delete command
    delete_parser = subparsers.add_parser('delete', help='Delete infrastructure')
    delete_parser.add_argument('id', help='Infrastructure ID')
    delete_parser.add_argument('-f', '--force', action='store_true', help='Force delete')
    delete_parser.add_argument('-y', '--yes', action='store_true', help='Skip confirmation')
    delete_parser.add_argument('-w', '--wait', action='store_true', help='Wait for completion')
    
    # Task command
    task_parser = subparsers.add_parser('task', help='Get task status')
    task_parser.add_argument('id', help='Task ID')
    task_parser.add_argument('-w', '--wait', action='store_true', help='Wait for completion')
    
    # Providers command
    providers_parser = subparsers.add_parser('providers', help='List cloud providers')
    
    # Cost command
    cost_parser = subparsers.add_parser('cost', help='Estimate infrastructure cost')
    cost_parser.add_argument('-p', '--provider', default='aws',
                            choices=['aws', 'azure', 'gcp'], help='Cloud provider')
    cost_parser.add_argument('-s', '--size', default='small',
                            choices=['small', 'medium', 'large'], help='Environment size')
    cost_parser.add_argument('-n', '--nodes', type=int, help='Number of nodes')
    cost_parser.add_argument('--database', action='store_true', default=True,
                            help='Include database')
    cost_parser.add_argument('--db-size', default='small',
                            choices=['small', 'medium', 'large'], help='Database size')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Load token from file if not provided
    token = args.token
    if not token:
        token_file = os.path.expanduser("~/.ssm/token")
        if os.path.exists(token_file):
            with open(token_file) as f:
                token = f.read().strip()
    
    client = SSMClient(args.url, token)
    
    # Add json flag to args for commands that support it
    if hasattr(args, 'json') and args.json:
        pass  # Already set
    elif hasattr(parser, 'json'):
        args.json = parser.json
    
    commands = {
        'login': cmd_login,
        'create': cmd_create,
        'list': cmd_list,
        'delete': cmd_delete,
        'task': cmd_task,
        'providers': cmd_providers,
        'cost': cmd_cost,
    }
    
    if args.command in commands:
        commands[args.command](args, client)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
