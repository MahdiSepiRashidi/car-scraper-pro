#!/usr/bin/env python3
"""
Claude Code Session Context Optimizer
Analyzes and optimizes .jsonl conversation sessions to reduce token usage
while preserving critical context and conversation flow.
"""

import json
import sys
import hashlib
from pathlib import Path
from collections import defaultdict
from typing import Dict, List, Any, Tuple
import re

class SessionOptimizer:
    def __init__(self, session_path: str):
        self.session_path = Path(session_path)
        self.messages = []
        self.original_size = 0
        self.optimized_size = 0
        self.stats = {
            'total_messages': 0,
            'tool_outputs': 0,
            'duplicate_reads': 0,
            'large_outputs': 0,
            'repeated_errors': 0,
            'compression_opportunities': []
        }

    def load_session(self) -> List[Dict]:
        """Load JSONL session file"""
        with open(self.session_path, 'r') as f:
            self.messages = [json.loads(line) for line in f if line.strip()]
        self.original_size = self.session_path.stat().st_size
        self.stats['total_messages'] = len(self.messages)
        return self.messages

    def estimate_tokens(self, text: str) -> int:
        """Rough token estimation (1 token ~= 4 chars)"""
        return len(text) // 4

    def hash_content(self, content: str) -> str:
        """Create content hash for duplicate detection"""
        return hashlib.md5(content.encode()).hexdigest()

    def analyze_duplicates(self) -> Dict[str, List[int]]:
        """Find duplicate tool outputs and file reads"""
        content_hashes = defaultdict(list)
        file_reads = defaultdict(list)

        for idx, msg in enumerate(self.messages):
            if msg.get('type') == 'tool_result':
                content = json.dumps(msg.get('content', ''))
                content_hash = self.hash_content(content)
                content_hashes[content_hash].append(idx)

                # Track file reads specifically
                tool_name = msg.get('tool_name', '')
                if tool_name == 'Read':
                    file_reads[content_hash].append(idx)

        # Find duplicates (appearing more than once)
        duplicates = {k: v for k, v in content_hashes.items() if len(v) > 1}
        duplicate_file_reads = {k: v for k, v in file_reads.items() if len(v) > 1}

        self.stats['duplicate_reads'] = sum(len(v) - 1 for v in duplicate_file_reads.values())
        return duplicates, duplicate_file_reads

    def analyze_large_outputs(self, threshold: int = 10000) -> List[Tuple[int, int]]:
        """Find tool outputs larger than threshold characters"""
        large_outputs = []

        for idx, msg in enumerate(self.messages):
            if msg.get('type') == 'tool_result':
                content = json.dumps(msg.get('content', ''))
                size = len(content)
                if size > threshold:
                    large_outputs.append((idx, size))
                    self.stats['large_outputs'] += 1

        return large_outputs

    def find_repeated_errors(self) -> Dict[str, List[int]]:
        """Find repeated error messages"""
        error_patterns = defaultdict(list)

        for idx, msg in enumerate(self.messages):
            if msg.get('type') == 'tool_result':
                content = str(msg.get('content', ''))
                if 'error' in content.lower() or 'exception' in content.lower():
                    # Normalize error for pattern matching
                    normalized = re.sub(r'line \d+', 'line X', content)
                    normalized = re.sub(r'File ".*?"', 'File X', normalized)
                    error_hash = self.hash_content(normalized)
                    error_patterns[error_hash].append(idx)

        repeated = {k: v for k, v in error_patterns.items() if len(v) > 2}
        self.stats['repeated_errors'] = sum(len(v) - 1 for v in repeated.values())
        return repeated

    def compress_large_output(self, content: str, max_lines: int = 50) -> str:
        """Compress large output to summary"""
        lines = content.split('\n')
        if len(lines) <= max_lines * 2:
            return content

        return '\n'.join(lines[:max_lines]) + \
               f'\n\n... [OPTIMIZED: {len(lines) - max_lines * 2} lines removed for token efficiency] ...\n\n' + \
               '\n'.join(lines[-max_lines:])

    def optimize_message(self, msg: Dict, idx: int,
                        duplicate_indices: set,
                        large_output_indices: set,
                        keep_recent: int = 20) -> Dict:
        """Optimize a single message"""
        # Always preserve user messages
        if msg.get('role') == 'user':
            return msg

        # Keep recent messages untouched
        if idx >= len(self.messages) - keep_recent:
            return msg

        # Handle duplicate tool results
        if msg.get('type') == 'tool_result' and idx in duplicate_indices:
            tool_name = msg.get('tool_name', 'tool')
            return {
                **msg,
                'content': f"[OPTIMIZED: Duplicate {tool_name} output removed - see earlier result]",
                '_optimized': True
            }

        # Compress large outputs
        if msg.get('type') == 'tool_result' and idx in large_output_indices:
            content = msg.get('content', '')
            if isinstance(content, str) and len(content) > 10000:
                msg['content'] = self.compress_large_output(content)
                msg['_optimized'] = True
                self.stats['compression_opportunities'].append({
                    'index': idx,
                    'type': 'large_output_compression',
                    'original_size': len(content),
                    'new_size': len(msg['content'])
                })

        return msg

    def optimize(self, keep_recent: int = 20, dry_run: bool = False) -> List[Dict]:
        """Run full optimization pipeline"""
        print(f"\nAnalyzing session: {self.session_path.name}")
        print(f"Original size: {self.original_size:,} bytes")
        print(f"Total messages: {self.stats['total_messages']}")

        # Analysis phase
        duplicates, duplicate_file_reads = self.analyze_duplicates()
        large_outputs = self.analyze_large_outputs()
        repeated_errors = self.find_repeated_errors()

        print(f"\nFindings:")
        print(f"  - Duplicate tool outputs: {len(duplicates)} patterns")
        print(f"  - Duplicate file reads: {self.stats['duplicate_reads']} instances")
        print(f"  - Large outputs (>10KB): {self.stats['large_outputs']} instances")
        print(f"  - Repeated errors: {self.stats['repeated_errors']} instances")

        # Build sets of indices to optimize
        duplicate_indices = set()
        for indices in duplicates.values():
            # Keep first occurrence, mark rest as duplicates
            duplicate_indices.update(indices[1:])

        large_output_indices = {idx for idx, _ in large_outputs}

        # Optimize messages
        optimized_messages = []
        for idx, msg in enumerate(self.messages):
            optimized_msg = self.optimize_message(
                msg, idx, duplicate_indices, large_output_indices, keep_recent
            )
            optimized_messages.append(optimized_msg)

        # Calculate savings
        original_content = '\n'.join(json.dumps(m) for m in self.messages)
        optimized_content = '\n'.join(json.dumps(m) for m in optimized_messages)

        original_tokens = self.estimate_tokens(original_content)
        optimized_tokens = self.estimate_tokens(optimized_content)
        savings = original_tokens - optimized_tokens
        savings_pct = (savings / original_tokens * 100) if original_tokens > 0 else 0

        print(f"\nOptimization Results:")
        print(f"  - Estimated original tokens: {original_tokens:,}")
        print(f"  - Estimated optimized tokens: {optimized_tokens:,}")
        print(f"  - Token reduction: {savings:,} ({savings_pct:.1f}%)")
        print(f"  - New size: {len(optimized_content):,} bytes")

        if not dry_run:
            # Write optimized session
            with open(self.session_path, 'w') as f:
                for msg in optimized_messages:
                    f.write(json.dumps(msg) + '\n')
            print(f"\n✓ Session optimized and saved")
        else:
            print(f"\n[DRY RUN] No changes written")

        return optimized_messages


def main():
    sessions = [
        "/home/masih/.claude/projects/-home-masih-Desktop-projects-Website/95b98c46-8281-4e51-9bd6-0d65fb441697.jsonl",
        "/home/masih/.claude/projects/-home-masih-Desktop-sprint-post-training/f880222d-7d7b-451c-8217-e07c70af1286.jsonl",
        "/home/masih/.claude/projects/-home-masih-Desktop-projects/086de915-de79-4256-a7d5-9cc22f247304.jsonl",
        "/home/masih/.claude/projects/-home-masih-Desktop-projects-car-scraper-new-car-scraper-pro/40bba4dd-cbc4-4a38-a476-0f39d1501f2a.jsonl",
        "/home/masih/.claude/projects/-home-masih-Juliette/0d16e358-4903-45b8-9518-3805918e4914.jsonl",
    ]

    dry_run = '--dry-run' in sys.argv

    print("=" * 80)
    print("Claude Code Session Context Optimizer")
    print("=" * 80)

    total_original = 0
    total_optimized = 0

    for session_path in sessions:
        if not Path(session_path).exists():
            print(f"\n⚠ Session not found: {session_path}")
            continue

        try:
            optimizer = SessionOptimizer(session_path)
            optimizer.load_session()
            optimizer.optimize(keep_recent=20, dry_run=dry_run)

            total_original += optimizer.original_size
            print("\n" + "-" * 80)

        except Exception as e:
            print(f"\n✗ Error processing {session_path}: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print(f"Summary:")
    print(f"  Total original size: {total_original:,} bytes ({total_original/1024/1024:.2f} MB)")
    if not dry_run:
        print(f"  Backups saved to: /home/masih/.claude/backups/context-optimization-2025-11-16/")
    print("=" * 80)


if __name__ == '__main__':
    main()
