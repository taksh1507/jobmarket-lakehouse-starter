#!/usr/bin/env python3
"""
Scan staged Git files for sensitive credentials, secrets, and unmasked AWS account numbers.
"""
import re
import subprocess
import sys

def main():
    files = subprocess.check_output(['git', 'diff', '--cached', '--name-only'], text=True).splitlines()

    secret_patterns = [
        ('AWS Access Key ID', re.compile(r'(A3T[A-Z0-9]|AKIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|ASIA)[A-Z0-9]{16}')),
        ('AWS Secret Key Pattern', re.compile(r'(?i)aws_secret_access_key\s*[:=]\s*[A-Za-z0-9/+=]{40}')),
        ('GitHub Token', re.compile(r'(ghp_[a-zA-Z0-9]{36}|gho_[a-zA-Z0-9]{36}|github_pat_[a-zA-Z0-9_]{82})')),
        ('Private Key Header', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----')),
        ('Generic Secret Assignment', re.compile(r'(?i)(api[_-]?key|secret[_-]?key|password|auth[_-]?token)\s*[:=]\s*[\'\"][0-9a-zA-Z\-_]{16,}[\'\"]')),
        ('Unmasked AWS Account ID (163362)', re.compile(r'\b163362\d{6}\b')),
    ]

    findings = []

    for f in files:
        if not f.strip():
            continue
        try:
            content = subprocess.check_output(['git', 'show', f':{f}'], text=True, errors='ignore')
            for lineno, line in enumerate(content.splitlines(), 1):
                # Ignore comment-only placeholders
                if any(k in line.lower() for k in ['placeholder', 'example', 'your-', 'xxxx', 'mock', 'fake', '<account']):
                    continue
                for name, pattern in secret_patterns:
                    m = pattern.search(line)
                    if m:
                        matched = m.group(0)
                        # Filter out false positives
                        if 'github.actions.githubusercontent.com' in line:
                            continue
                        findings.append((f, lineno, name, matched[:8] + '...' + matched[-4:] if len(matched) > 12 else matched))
        except Exception as e:
            print(f"Warning: could not inspect {f}: {e}")

    if findings:
        print(f"\n[ALERT] Security Scan detected {len(findings)} potential secret(s):")
        for f, lineno, name, match in findings:
            print(f"  - {f}:{lineno} [{name}] -> {match}")
        sys.exit(1)
    else:
        print(f"\n[CLEAN] Security scan passed: 0 secrets found across {len(files)} staged files.")
        sys.exit(0)

if __name__ == '__main__':
    main()

