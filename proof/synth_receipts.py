# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Made-up receipts (ML0): the generator is `household/synth.py`, which the AI model page's self-test uses too.

    .venv/bin/python proof/synth_receipts.py [--count 50] [--first 1] [--out proof/synth]
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household.synth import *  # noqa: E402,F403
from household.synth import main  # noqa: E402

if __name__ == "__main__":
    main()
