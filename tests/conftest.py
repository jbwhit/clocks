"""Let a failed assert in the shared page readers say what was wrong.

pytest expands asserts in test files on its own, and in a helper module only
if the module is registered before it is first imported.
"""

import pytest

pytest.register_assert_rewrite("_site_source")
