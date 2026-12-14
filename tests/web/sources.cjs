// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The page's files are ES modules (T-7). These tests run a slice of a real file in a plain context and hand it fakes
// for everything it uses, so the module lines are in the way: an import would bring in the real file, and `export` is
// only a mark for the other files. `plain()` takes both off, and nothing else, so what runs is still the real code.
"use strict";
const fs = require("node:fs");

const plain = (src) => src.replace(/^import [^\n]*;\n/gm, "").replace(/^export (?=const |let |var |function |async |class )/gm, "");
const readPlain = (file) => plain(fs.readFileSync(file, "utf8"));

module.exports = { plain, readPlain };
