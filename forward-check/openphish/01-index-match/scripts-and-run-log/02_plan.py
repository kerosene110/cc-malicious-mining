#!/usr/bin/env python3
"""Step 2: choose the Common Crawl index blocks that can hold any feed domain.

Downloads the crawl's cluster.idx (checked against its pinned SHA-256), builds
the feed table from feed/ with the pinned Public Suffix List, turns each private
domain into a SURT prefix and binary-searches cluster.idx for the blocks to read.
"""
from pathlib import Path
from common import BASE, PSL_FILE, SuffixList, snapshots, plan, get, check_pinned

def main():
    path=Path('cluster.idx')
    if not path.exists(): get(BASE+'cluster.idx',target=path)
    check_pinned(path,'cluster.idx')
    rows,manifest=snapshots(SuffixList(PSL_FILE))
    items,total=plan(rows)
    print(f'{len(manifest)} commits, {len(rows)} URLs, {len(items)}/{total} index blocks, {sum(x[2] for x in items)/1e6:.1f} MB',flush=True)
if __name__=='__main__': main()
