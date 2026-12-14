<!--
SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Contributor License Agreement

Yusri Household is published under the [AGPL-3.0-or-later](LICENSE). The same code is also licensed
separately, under the copyright holder's own terms, for the Yusri phone apps, which are paid and not
open source.

That second use is why this agreement exists. Without it, a contribution could only ever be used under
the AGPL, and the phone apps could not carry it.

**Before a pull request is merged, you agree to this. It takes one comment, once.**

## What you agree to

1. **You wrote it, or you have the right to give it.** The contribution is your own work, or you have
   permission from whoever owns it. If your employer owns what you write, you have their agreement.
2. **You keep your copyright.** Nothing here transfers it. You remain the owner of your contribution and
   may use it anywhere else you like, including in your own projects.
3. **You grant a licence, not ownership.** You give the project's copyright holder a perpetual,
   worldwide, royalty-free, irrevocable licence to use, copy, change, publish and sublicense your
   contribution, **under the AGPL and under other licences, including closed-source and commercial
   ones**.
4. **You grant the patent rights you hold** that your contribution needs, on the same terms.
5. **No warranty.** You give the contribution as it is, with no guarantee that it works or is fit for
   anything.

Your contribution is published in this repository under the AGPL like the rest of it, with your name in
the git history.

## What you are not agreeing to

- You are not giving up your own copyright.
- You are not promising to keep maintaining the contribution.
- You are not agreeing to anything about code you did not write.

## How to accept it

Open your pull request as usual. On your first one, a check named **contributor-agreement** asks you to
agree, and leaves a comment saying so. Write exactly this line as a comment on the pull request:

```
I have read CLA.md and I agree to it.
```

The check turns green within a minute. Your name is then recorded in
[`.github/cla-signatures.json`](.github/cla-signatures.json), so you are not asked again on any later
pull request.

The check is run by [`.github/workflows/cla.yml`](.github/workflows/cla.yml), which reads the comments on
the pull request and nothing else. If it does not seem to be working, say so in the pull request and the
repository owner will sort it out there.

## Why not just a sign-off line

A `Signed-off-by` line (the Developer Certificate of Origin) says you have the right to contribute what
you wrote. It does not grant the extra permission in point 3, so it cannot answer the question this
project has to answer. That is the only reason this project asks for an agreement instead.

## Questions

Open an [issue](https://github.com/Alswied/yusri/issues/new/choose). If you would rather not sign,
a bug report, a clearer German or English sentence, a test on Linux or Windows, or a made-up receipt that
trips the reader up are all welcome and need no agreement at all.
