# Skadi encryption protocol, version 1.1

This document is for people who write a client: web now, Android and iOS later. The server never
needs any of it, because it never decrypts. [vectors/v1.json](vectors/v1.json) has known answers for
every operation, and `schemas` describes every document. Version 1.1 adds [section 7](#7-trust-in-keys-since-11)
and [vectors/v1.1.json](vectors/v1.1.json). Nothing of version 1 changed, so a client of 1.0 still works.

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
| Operator who swaps the key of an admin before an athlete shares | Clients seal only to keys that a person compared (7.3) |
| Operator who replays an older backup of a vault | The client keeps its newer local copy (7.6) |
| Operator who moves an envelope, or serves one that expired | The client checks the address and the date before it decrypts (7.7) |
| First use of a key that nobody compared | **Not prevented.** The client says "not confirmed" until a person compares |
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

## 7. Trust in keys (since 1.1)

The server decides who is in a team and publishes the public keys. Without more, it could list a key
of its own for an admin. Version 1.1 makes clients trust a key only after a person compared it. This
section adds client rules. No document of version 1 changes: `vault.json` keeps `version` 1, because
only members of the encrypted content are added.

### 7.1 Fingerprint of a user key

The first 10 bytes of `SHA-256("skadi/user-public/1" ‖ "\n" ‖ user id ‖ "\n" ‖ public key)` in base32,
shown as four groups of four. The user id is in the hash so that one key under two accounts shows two
fingerprints. Two people compare it by voice or in person, not through Skadi.

### 7.2 Check an opened team key

After a client opens a wrap of the team key (section 3):

1. Derive the public point from the private scalar. The optional public key inside PKCS #8 is not
   trusted and is never read.
2. It has to equal the public key that the server lists for that version, byte for byte.
3. For a fresh pair `(e, E)`, `ECDH(d, E)` has to equal `ECDH(e, P)`.

Refuse the key and show an error when any step fails. Vectors: `key_match`.

### 7.3 People that a vault trusts

The content of a vault gets a member `people`: user id to `{public_key, compared}`. `compared` is true
only after the person confirmed the fingerprint of 7.1.

- Seal a team key only to a key in `people` with `compared: true`. Seal the own copy only to the own key
  of the vault.
- A key that is new, or differs from the one in `people`, needs a comparison. A client never replaces it
  silently and says that it changed.
- An admin records the fingerprint of the team key (section 3) in `trusted`, by team id, when its own
  wrap passes 7.2.

### 7.4 Bootstrap

The creator of a team adds the own key with `compared: true`. Another admin is added only by a
comparison. A vault from before 1.1 gets `people` once after it is unlocked, with every key of the teams
as `compared: false`, so the interface shows "not confirmed" and never trusts it by first use again.

### 7.5 Rotation and loss

A user key changes only with a new vault. Others see "changed", compare, and give access again. After a
lost device, or when an admin leaves, an admin creates the next team key version ("Trocar a chave"). The
server deletes the open envelopes of the old version, and they would die at their expiry in 30 days at
the latest.

### 7.6 Rollback

The server keeps the latest backup of a vault and its `revision`. A client replaces its stored copy with a
backup only when `backup.revision` equals the revision the server reports and is greater than the
revision of the stored document. Otherwise it keeps the local copy and tells the person. Vectors:
`rollback`.

### 7.7 Envelope address

Before a client decrypts an envelope it checks, against what it asked for, `team_id`, `team_key_version`,
`race_id`, and `athlete_id`. `distance_id` is the distance of the enrollment, or the race id when the
enrollment has none. `expires_at` has to be after the time of the device. Each envelope id counts once in
an answer. The context of section 4 already makes a moved envelope fail to open. This check also
refuses it without trying. Vectors: `envelope_checks`.

### 7.8 Handover of the audit key (optional)

The audit key of the server (section 6) may change. A document `handovers[]` can carry the new
`public_key`, the `from_sequence` of the first entry it signs, and a `signature` of the old key: ECDSA
P-256 with SHA-256 over the context `skadi/audit-key-change/1`, `from_sequence`, `public_key`, as `r ‖ s`.
A client that holds the old key accepts the new one from that sequence. It is useless if the old key
leaked, and the first key a client sees is trusted on first use. The service does not publish
handovers yet. Vectors: `handover`.

### What this does not protect

- Web code that an operator changes. A client that runs it can do anything.
- A person who compares a fingerprint carelessly.
- Who is in a team. The server decides it.
- A rollback of a vault that a device never stored.
- The sender of a wrap. Wraps do not carry the sender's signature, which a protocol 2 may add.
- A lost device that is still unlocked, until the team key rotates.
- The clock of the device, which decides when an envelope has expired.
- Metadata: who shared with whom, and when.
- A client that has not updated and keeps the old rules.

## Change rules

A new format gets a new number in its context and a new vector file. Old vectors never change. Version 1.1
adds rules and `v1.1.json`, and no format, so `v1.json` stays as it is.
