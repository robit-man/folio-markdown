# What we built

A user can run a NOCLIP witness on a USB-powered ESP32-C6, move it to another network, and reconnect with the **same private 64-hex key**. That board can hold an exact copy of a publicly released Proof of Moment artifact, sign a receipt for storing it, and serve the proof back later. The operator can recover and verify that copy even if NOCLIP’s primary artifact store is unreachable. This is the pilot on [branch `robit/esp-tty-microvalidator`](https://github.com/DavionKalhen/noclip-platform/tree/robit/esp-tty-microvalidator).

## The 64-hex key makes the node portable

The board keeps a random, 32-byte seed in ESP32 nonvolatile storage under `tty-node`. At boot, ESP-TTY combines that seed with the board’s factory MAC using HMAC-SHA-256. From the result it derives a **host registration credential** and a **client connection capability**, each with its own derivation label. The 64-hex string is the client capability. The IP address, Wi-Fi name, and carrier are outside that derivation. Keep the same board and preserve NVS during a reflash, and the same capability comes back. [ESP-TTY identity derivation](/home/roko/Documents/Projects/Adjacent/esp-tty/node.ino:1465)

The node connects **outbound**, so a user can host it behind a home router without setting up port forwarding. ESP-TTY retains saved Wi-Fi profiles and remembers the last successful carrier. The pilot’s default registry has one NATS route and two Nostr routes. If a carrier fails, the firmware can try another configured route. Clients use the existing capability to open a **fresh** encrypted session when the device returns. A reachable carrier, working DNS, and a usable clock for TLS are the network prerequisites. [Connectivity and identity guide](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/README.md:5) · [Default route registry](/home/roko/Documents/Projects/Adjacent/esp-tty/providers.production.json)

TLS protects the connection to the carrier. Inside it, the operator and the ESP run `Noise_NNpsk0_25519_AESGCM_SHA256`, using the shared capability and fresh ephemeral X25519 keys. The carrier forwards encrypted application frames and can observe routing, timing, and frame sizes. The firmware build reuses this stack directly from a pinned ESP-TTY revision, including encrypted `ping`/`pong`, and plugs the witness commands into its authenticated request handler. [ESP-TTY security model](/home/roko/Documents/Projects/Adjacent/esp-tty/README.md:698) · [Noise specification](https://noiseprotocol.org/noise.html) · [Firmware builder](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/build.py:13)

## How a proof ends up on the board

```mermaid
sequenceDiagram
    participant O as NOCLIP operator
    participant C as User's ESP32-C6
    participant F as LittleFS
    Note over O,C: Application messages travel through ESP-TTY over Noise
    O->>O: Verify Moment proof under the admitted image
    O->>C: Signed assignment and artifact chunks
    C->>F: Stage bytes, read back, and check SHA-256
    C->>F: Commit artifact and device signature together
    C-->>O: Signed storage receipt
    O->>C: Request a later read
    C-->>O: Return the exact artifact bytes
    O->>O: Check digest and rerun proof verification
```

1. **The coordinator authorizes the copy.** The operator runs NOCLIP’s native Moment verifier on the exact receipt bytes under a policy-admitted image. It then signs a **188-byte assignment** binding the assignment ID, enrolled node, contributor and stream, artifact digest and size, epoch, sequence, retention deadline, and Moment image. The coordinator’s private key stays on the host, and the firmware carries its public key. [Operator assignment code](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/operator.mjs:119)
2. **The board checks and commits the bytes.** It checks the assignment signature, verifies that the assignment targets its enrolled key, and enforces size and retention limits. It takes chunks of up to **512 artifact bytes** inside the existing 2 KiB encrypted control frames. At commit, it rereads the staged file, recomputes SHA-256, writes and checks the signature footer, and renames the completed record into place in LittleFS. Only then does it return the signed receipt. [Assignment validation](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/witness.h:246) · [Commit code](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/witness.h:342) · [LittleFS design](https://github.com/littlefs-project/littlefs/blob/master/README.md)
3. **Recovery gives you the original proof artifact.** The operator verifies the storage signature over the saved assignment using the enrolled public key, downloads the chunks, and checks the complete digest before writing the recovered file. It can then run the native verifier on that file. Retrieval uses the saved assignment and the witness connection, so the primary artifact store can be unavailable during the read. [Retrieval code](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/operator.mjs:219)

The retry behavior matters on unreliable networks. If the session drops before commit, the board clears the partial upload and the next attempt can start over. If the board committed successfully and only the reply was lost, retrying the **same assignment** returns the stored signature. That gives an operator one stable receipt for one committed record even when the network drops at the worst moment. [Upload and retry logic](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/witness.h:265)

## What each response tells NOCLIP

The ESP generates a **second, independent P-256 signing key** in NVS under `noclip-witness`. The 64-hex capability gets the operator into the encrypted session. The enrolled P-256 public key lets the operator check evidence from that witness, including evidence saved outside the session. Assignment, storage, and status signatures each have their own signing domain. [Pilot signature contract](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/README.md:54)

| Check | What you learn |
|---|---|
| Encrypted `ping` | The node responds over the current relay path. |
| Signed `status` | The enrolled key signed a fresh random challenge and the board’s clock and storage readiness flags. |
| Storage receipt | The enrolled signer recorded a commit for this exact assignment and artifact digest. |
| Fresh `get` | The witness path returned a complete copy matching the expected digest at the time of the read. |
| Native `verify` | The recovered receipt passes the Moment verifier under the admitted image. |

That means NOCLIP could report **a verified proof with two recently retrieved copies**. If one goes offline tomorrow, availability drops while the earlier signatures and proof can still be checked. Location, physical-source claims, and transparency-log consistency each require their own evidence. An independent log witness would keep its previous checkpoint, verify a consistency proof, and cosign the new checkpoint under its own key. [Proof of Moment R56](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/docs/spec/proof-of-moment.md:196) · [Independent witness work order](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/docs/workorders/WO-0002-independent-witness.md:42) · [C2SP witness protocol](https://c2sp.org/tlog-witness%40v1.0.0)

## What the pilot can handle

- **A real artifact fits.** The checked-in succinct Moment receipt is **224,426 bytes**, about **219 KiB**. A transfer takes **439 chunks**. The board caps each artifact at **256 KiB** and holds up to **four committed objects** as flash permits. The firmware compiled at **1,257,409 of 1,310,720 bytes** on the stock XIAO ESP32-C6 app partition. [Moment receipt fixture](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/schema/vectors/zk/moment_fusion_succinct/receipt.bin) · [Firmware bounds](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/witness.h:62)
- **The transport has a clear performance tradeoff.** The operator currently waits for each chunk reply. At an illustrative 100 ms round trip, the chunk exchanges alone would take about **44 seconds**. That makes a small rolling cache a sensible first use, and gives us a concrete number to measure on real carriers. [Upload loop](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/operator.mjs:189)
- **The workstation checks passed.** Both sketches compiled, the existing TTY client matched the ESP-TTY identity fixture, seven local transport tests passed, and NOCLIP’s native verifier accepted the genuine Moment fixture and rejected the development receipt. Physical Wi-Fi roaming, carrier failover, and power-loss recovery still need a board run. [Operator tests](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/operator.test.mjs) · [Hardware acceptance procedure](/work/Projects/noclip-unified/noclip-platform-esp-tty-microvalidator/tools/microvalidator/README.md:60)

The demo that puts it all together is three boards run by different operators, each holding the same receipt. Power off one, disable access to the primary store, and recover the exact bytes from a second board. Then bring the first board back on a different saved Wi-Fi network, reach it with its original 64-hex key, and repeat the assignment to confirm it returns the original storage receipt. That would demonstrate **independent recovery of verifiable evidence on hardware users control**.
