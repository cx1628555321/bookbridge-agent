"""Anonymize machine metadata before sharing UTF-8 text or test reports."""
import argparse
import ipaddress
from pathlib import Path
import re


def anonymize(content):
    content = re.sub(rb'hostname=([\x22\x27])[^\x22\x27]*\1', b'hostname="test-host"', content)
    content = re.sub(rb'/(?:Users|home)/[^\s\x22\x27`<>]+', b'/path/to/workspace', content)
    content = re.sub(rb'("(?:model_pid|pid|hostname|host_name)"\s*:\s*)(?:\d+|"[^"\n]*")', rb'\1null', content)
    def address(match):
        try:
            value = ipaddress.ip_address(match.group().decode())
        except ValueError:
            return match.group()
        return match.group() if value.is_loopback or value.is_unspecified else b'REDACTED_ADDRESS'
    return re.sub(rb'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])', address, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    content = args.input.read_bytes()
    content.decode('utf-8')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(anonymize(content))
    print('Anonymized report saved. Test outcomes and counts are retained.')


if __name__ == '__main__':
    main()
