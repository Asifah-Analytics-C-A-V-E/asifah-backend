"""A story with no real headline stays off the public lists. Run: python tests/test_no_headline.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import headline_sources as H

OUT = ['Untitled - Jordan Times', 'Untitled', 'untitled document', 'Untitled Page | Petra', '[Removed]', 'No title']
KEEP = ['Untitled painting sells for $4 million - Reuters', 'Jordan executes nine men - AP', 'No title defence for the champion - BBC', '']
bad = [t for t in OUT if H.news_items([{'title': t, 'source': 'X'}])] + [t for t in KEEP if not H.news_items([{'title': t, 'source': 'X'}])]
if not H.news_items([{'url': 'https://example.com/a', 'source': 'X'}]):
    bad.append('an item with no title key')
if H.news_only({'recent_headlines': [{'title': OUT[0]}], 'n': 2}, ('recent_headlines',)) != {'recent_headlines': [], 'n': 2}:
    bad.append('a saved read')
print('FAIL %s' % bad if bad else 'PASS: %d titles' % (len(OUT) + len(KEEP)))
sys.exit(bool(bad))
