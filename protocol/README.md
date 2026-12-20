# Skadi encryption protocol, version 1

This document is for people who write a client: web now, Android and iOS later. The server never
needs any of it, because it never decrypts. [vectors/v1.json](vectors/v1.json) has known answers for
every operation, and `schemas` describes every document.

## Goal and limits

Enrollment data (names, identity numbers, medical dates) leaves an athlete's device only encrypted
for the admins of one team, for one race, for a short time.

| Attacker | Result |
|---|---|
| Reads the database, backups, logs, or mail | Sees ciphertext, public keys, and who shared which fields when |
| Moves an envelope to another race, team, or athlete | The envelope does not open |
| Changes the expiry date or the list of fields | The envelope does not open |
| Removes or edits an audit entry | The chain breaks, and the athlete's copy shows it |
| Admin who keeps decrypted data | **Not prevented.** The log proves who fetched an envelope |
| Operator who replaces a team key with their own | **Detected only by people.** Clients show a fingerprint and warn when it changes |
| Operator who ships changed web code | **Not prevented on the web.** Native apps reduce this risk |

## Conventions

- Binary values are base64url without padding.
- `GCM` is AES-256-GCM with a random 12-byte `iv` and a 16-byte tag at the end of the ciphertext. Never
  use an `iv` twice with one key.
- `HKDF` is HKDF with SHA-256 and a 32-byte output.
- P-256 public keys are 65-byte uncompressed points. Private keys are PKCS #8.
- Identifiers are lowercase UUIDs. Times are UTC with seconds, such as `2027-03-01T22:00:00Z`.
- **Context:** text lines joined by `\n`, without a final newline, as UTF-8. No value may contain a
  newline. The context is the additional data of `GCM`, so it is authenticated and not sent.
- **Canonical JSON:** UTF-8, keys in ascending order of code points, no spaces, only the escapes that
  JSON requires. Values are strings, integers, `null`, arrays, or objects.
- A client refuses a document with a `version` it does not know.

## 1. Vault

The vault is one JSON document on the device. The server can hold a copy as a backup.

1. Normalize the passphrase with NFKC and encode it as UTF-8. Require at least 12 characters.
2. `wrapping key = Argon2id(passphrase, salt, memory 65536 KiB, 3 passes, 1 lane, 32 bytes)` with a
   random 16-byte salt. A reader accepts stronger parameters, up to 1 GiB and 10 passes, and refuses
   weaker ones.
3. Create a random 32-byte vault key once. Wrap it: `GCM(wrapping key, vault key)` with the context
   `skadi/vault-key/1`, user id, `passphrase`.
4. Encrypt the canonical JSON of the content with `GCM(vault key, content)` and the context
   `skadi/vault/1`, user id, revision. The revision grows by one with each change.

**Passkey:** a second wrap with the method `passkey`. Its wrapping key is
`HKDF(PRF output, salt = empty, info = "skadi/passkey/1")`, where the PRF output comes from the
WebAuthn `prf` extension. The context ends with `passkey` instead of `passphrase`.

A new passphrase replaces one wrap. The vault key and the content stay the same. Nobody can recover a
forgotten passphrase. Signing in and resetting the account password have no connection to it.

The content is one object. All clients of an account read the same backup, so a client keeps members that
it does not know.

| Member | Content |
|---|---|
| `profile` | Section 5 |
| `public_key`, `private_key` | The P-256 key pair of the user |
| `salt` | Salt of the profile checksum |
| `consent` | `ask`, or `signup` to share when the athlete signs up |
| `trusted` | Fingerprint that the user accepted, by team id |
| `audit` | Copy of the log: `public_key` of the server, `sequence` and `hash` of the last entry, and `lines` with `entry`, `hash`, and `signature` |

## 2. Sealing to a public key

Used for team keys and envelopes. `R` is the public key of the receiver.

1. Create a new P-256 key pair `(e, E)` for this message only.
2. `key = HKDF(ECDH(e, R), salt = E ‖ R, info = context)`. The ECDH result is the 32-byte x coordinate.
3. `ciphertext = GCM(key, plaintext)` with the same context as additional data.
4. Send `E`, `iv`, and `ciphertext`. Forget `e` and `key`.

This has the structure of HPKE (RFC 9180). It is not HPKE, because the Web Crypto API has no HPKE and
this form needs no extra library.

## 3. Team key

Each team has one key pair per version, created on the device of an admin. The private key, as PKCS #8,
is sealed once for each admin with the context `skadi/team-key/1`, team id, version, admin id.

- An admin joins: another admin seals the current private key for them.
- An admin leaves: a remaining admin creates the next version. The server deletes every open envelope
  of the old version, and athletes share again.

**Fingerprint:** the first 10 bytes of `SHA-256("skadi/team-public/1" ‖ "\n" ‖ team id ‖ "\n" ‖ public key)`
in base32, shown as four groups of four. Clients show it to athletes and admins, remember it, and ask for
confirmation when it changes.

## 4. Envelope

Sealed to the public key of the team. The context has these lines:

```text
skadi/envelope/1
team id
team key version
race id
distance id
athlete id
envelope id
field names, ascending, joined by commas
expiry time
```

While a race has no distances yet, the race id also stands in the line of the distance.

The plaintext is the canonical JSON of `{"fields": {name: value}}`, followed by spaces up to the next
multiple of 1024 bytes. The padding hides the length of the values. The client creates the envelope id.

The expiry is at most 72 hours away for a single approval. For approval on sign-up it is the team deadline
plus 72 hours, and at most 30 days away. The server refuses a later expiry and deletes the envelope then.

## 5. Profile

| Field | Content |
|---|---|
| `full_name` | Legal name |
| `birth_date` | `YYYY-MM-DD` |
| `gender` | `F`, `M`, or `X` |
| `nationality` | ISO 3166-1 alpha-2 |
| `id_document` | Number of the identity document |
| `tax_number` | Tax number |
| `license_number`, `license_expiry` | Federation license |
| `medical_expiry` | Day the medical certificate ends |
| `shirt_size` | Such as `M` |
| `phone` | E.164 |
| `emergency_contact` | Name and phone |
| `meal_preference` | Free text |

Every value is a string. A missing value is left out.

**Checksum:** `HMAC-SHA256(salt, "skadi/profile/1" ‖ "\n" ‖ canonical JSON of the profile)` with a random
32-byte salt that stays in the vault. The server stores it, so another device can see that its copy is old.
Without the salt it says nothing about the values. Never send an unsalted hash of an identity number:
there are too few numbers to hide one.

## 6. Audit log

The server keeps one chain for each athlete. An entry is the canonical JSON of the fields in
[schemas/audit-entry.json](schemas/audit-entry.json).

- `hash = SHA-256("skadi/audit/1" ‖ "\n" ‖ previous hash as hex ‖ "\n" ‖ entry)`. The first previous hash is
  64 zeros.
- `signature = ECDSA P-256 with SHA-256 over the 32 bytes of hash`, as `r ‖ s` in 64 bytes.

Clients keep their copy and the public key of the server. They check that each new page continues the last
entry they hold. The action `exported` is a statement by the admin's browser. The server can only prove
`opened`, which means that it sent the envelope.

## Change rules

A new format gets a new number in its context and a new vector file. Old vectors never change.
