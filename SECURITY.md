# Security policy

## Reporting a problem

Please don't open a public issue. Use GitHub's private reporting: **Security → Report a vulnerability**.

You'll get a reply within 7 days. Please allow up to 90 days for a fix before talking about it publicly.

## Supported versions

Only the latest version gets fixes.

## What Yusri assumes

Yusri is built for a private home network. Without PINs, anyone on that network can open it. A family can give people personal PINs (stored only as scrypt hashes, five wrong tries then a one-minute wait for everyone, doubling for the PIN that was tried with each further five up to an hour; a right PIN clears only the wrong tries at that PIN), and then only signed-in devices get answers, admin pages need an admin, and children reach only what a parent allowed. PINs keep curious guests and children out; they are not a defence against a determined attacker on the same network, and plain HTTP can be read by anyone on it (an admin switches on HTTPS under More → Settings → Where your data lives → HTTPS to close that). **Never expose Yusri to the internet**, and don't report the lack of internet-grade logins as a vulnerability.

## What matters most

- Another website making changes in Yusri through someone's browser, or reading it through DNS rebinding. Yusri answers only requests whose Host is a home address: `localhost`, a private IP address, a `.local` name, the computer's own name, or a name the family added in `HOUSEHOLD_HOSTS`. Anything else gets `400 unknown_host`
- Household data leaving the computer
- Text on a receipt or in a request making the AI change data without the person's confirmation
- Yusri giving medical advice
- Photos being kept on disk
- Getting past a PIN, an admin-only page or a child's limits from a device on the home network

Please leave out real receipts and household data from reports.
