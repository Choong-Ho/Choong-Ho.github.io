"""Correct only the two MMS navigation links and their locale entry in index.html."""
from pathlib import Path
import re

path = Path("index.html")
original = path.read_bytes()
text = original.decode("utf-8")
old = "MMS 클라이언트 기술 설계 및 실행 시연"
new = "MMS 클라이언트 기술 설계·시연 보기"
old_en = "MMS client architecture & interactive demonstration"
new_en = "View MMS client architecture & interactive demo"

# Class and link text must use the same convention as the surrounding design links.
for link_id in ("mms-client-portfolio", "design-mms-client-portfolio"):
    before = '<a class="resource-action" data-analytics-id="' + link_id + '"'
    after = '<a class="design-jump resource-action" data-analytics-id="' + link_id + '"'
    if text.count(before) == 1:
        text = text.replace(before, after, 1)
    else:
        assert text.count(after) == 1, link_id
if old in text:
    assert text.count(old) == 3 and text.count(old_en) == 1
    text = text.replace(old, new).replace(old_en, new_en)
assert text.count(new) == 3 and text.count(new_en) == 1
assert len(re.findall(r'<a class="design-jump resource-action" data-analytics-id="(?:mms-client-portfolio|design-mms-client-portfolio)" href="\./mms/">', text)) == 2
result = text.encode("utf-8")
if result != original:
    path.write_bytes(result)
    print("Patched two MMS index links and their Korean/English locale entry.")
else:
    print("Index links already match the existing design-link convention.")
