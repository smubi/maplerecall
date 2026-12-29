# MapleRecall — PocketBase Backend Setup Guide

This guide connects **MapleRecall** (`canadian_citizenship_prep.html`) to a lightweight **PocketBase** backend so you can manage **users** (accounts, cross-device progress sync, streaks, province choice) and **content** (all 306 *Discover Canada* questions, 10 chapters, and 38 H5P quick checks) through PocketBase's built-in `/_/` Admin UI—while keeping the app fast and offline-first.

---

## 1. Run PocketBase Locally (2 Minutes)

1. Download the PocketBase single binary for your OS from `https://pocketbase.io/docs/`.
2. Unzip it into a folder (e.g., `maplerecall-pb/`).
3. Start the server:
   ```bash
   ./pocketbase serve
   ```
4. Open the Admin UI at `http://127.0.0.1:8090/_/` and create your **superuser** account (this account has full access to all collections and users).

> **Tip:** Put `canadian_citizenship_prep.html` inside `maplerecall-pb/pb_public/index.html` and PocketBase will serve the frontend and API from the exact same origin (`http://127.0.0.1:8090`) with zero CORS issues.

---

## 2. Import the Collections Schema

1. In the Admin UI (`/_/`), go to **Settings → Import collections**.
2. Click **Load from JSON file** and select `maplerecall_pocketbase_schema.json`.
3. Choose **Merge with the existing collections** (do **not** wipe existing data if you have already created users).
4. Review the 4 collections and click **Confirm and import**:
   - **`users`** (`auth`): extends PocketBase's built-in auth collection with `role` (`learner` / `admin`), `province_code`, `daily_goal`, `exam_date`, `streak_days`, `freeze_used_at`, Pomodoro settings, `read_chapters`, and `guide_notes`.
   - **`chapters`** (`base`): stores Chapters 1–10 (`num`, `title`, `topic`, `summary`, `trap`, `preq_json`, `sections_json`, `facts_json`, `quick_checks_json`, `sort_task_json`, `version`, `is_active`).
   - **`questions`** (`base`): stores all 306 verified items (`qid`, `chapter`, `topic`, `q_type`, `prompt`, `options_json`, `answer_index`, `hint`, `explanation`, `alt_phrasings_json`, `version`, `is_active`).
   - **`user_card_state`** (`base`): syncs per-card FSRS scheduling and Smart Loop flags (`interval_days`, `ease`, `reps`, `due_at`, `seen`, `correct`, `fail_count`, `difficulty`, `stability`, `hypercorrect`, `lucky_correct`, `missed_in_exam`, `user_note`, `client_updated_at`).

---

## 3. Lock Down Security & Roles

Before going live, verify these two rules in `/_/`:

1. **Default learner signup role:** When someone registers from the frontend, always force `role: "learner"` or leave it uneditable by regular users. To prevent a user from upgrading themselves to `admin`, update the `users` collection **Update rule** in `/_/` to:
   ```text
   id = @request.auth.id && (@request.body.role:isset = false || @request.body.role = role)
   ```
2. **Promote your own admin account:** Sign up once as a normal user (or create a user in `/_/` → `users`) and set `role = "admin"` manually inside `/_/`. Only `admin` (or the superuser) can create, update, or delete `chapters` and `questions`.
3. **Public content rules:** `chapters` and `questions` allow public **list/view** only when `is_active = true`, so you can draft or hide new questions safely before publishing.
4. **Private progress rules:** `user_card_state` restricts **list/view/update/delete** strictly to `user = @request.auth.id` (or `admin`).

---

## 4. Connect MapleRecall (Offline-First Vanilla JS)

Add this lightweight helper to MapleRecall—no frameworks or build tools required. It keeps `localStorage` as the instant primary cache and syncs in the background whenever the user signs in:

```javascript
const PB_URL = ""; // "" when served from pb_public/, or "https://api.yourdomain.com"

async function pbFetch(path, opts = {}) {
  const token = localStorage.getItem("mr_pb_token");
  const headers = Object.assign(
    { "Content-Type": "application/json" },
    token ? { Authorization: "Bearer " + token } : {},
    opts.headers || {}
  );
  const res = await fetch(PB_URL + path, Object.assign({}, opts, { headers }));
  if (!res.ok) throw new Error("PocketBase " + res.status);
  return res.json();
}

// 1) Sign in an existing learner
async function pbLogin(email, password) {
  const data = await pbFetch("/api/collections/users/auth-with-password", {
    method: "POST",
    body: JSON.stringify({ identity: email, password })
  });
  localStorage.setItem("mr_pb_token", data.token);
  localStorage.setItem("mr_pb_user", JSON.stringify(data.record));
  return data.record;
}

// 2) Pull active questions (cached locally for offline use)
async function pbSyncQuestions() {
  const data = await pbFetch("/api/collections/questions/records?perPage=500&filter=(is_active=true)");
  const mapped = data.items.map((r) => ({
    id: r.qid,
    chapter: r.chapter,
    topic: r.topic,
    type: r.q_type,
    q: r.prompt,
    options: r.options_json,
    answer: r.answer_index,
    hint: r.hint || "",
    exp: r.explanation
  }));
  localStorage.setItem("mr_cached_questions", JSON.stringify(mapped));
  return mapped;
}

// 3) Upsert one card's FSRS progress after answering
async function pbPushCardState(userId, qid, card) {
  const payload = {
    user: userId,
    question_id: qid,
    interval_days: card.interval || 0,
    ease: card.ease || 2.5,
    reps: card.reps || 0,
    due_at: card.dueAt || 0,
    seen: card.seen || 0,
    correct: card.correct || 0,
    fail_count: card.failCount || 0,
    difficulty: card.difficulty || 5.0,
    stability: card.stability || 0,
    hypercorrect: !!card.hypercorrect,
    lucky_correct: !!card.luckyCorrect,
    missed_in_exam: !!card.missedInExam,
    user_note: card.userNote || "",
    client_updated_at: Date.now()
  };
  const filter = encodeURIComponent(`user="${userId}" && question_id="${qid}"`);
  const existing = await pbFetch(`/api/collections/user_card_state/records?filter=${filter}`);
  if (existing.items.length > 0) {
    return pbFetch(`/api/collections/user_card_state/records/${existing.items[0].id}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    });
  }
  return pbFetch("/api/collections/user_card_state/records", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}
```

### Recommended Sync Order
1. **On page load:** Immediately render cached `localStorage` data (works 100% offline).
2. **In background:** Call `pbSyncQuestions()` and `chapters` fetch to pull any admin edits made in `/_/`.
3. **On answer / mark-as-read:** Update `localStorage` immediately, then call `pbPushCardState(...)` if signed in.
4. **Conflict rule:** When merging `user_card_state` on a second device, keep the row with the higher `client_updated_at`.

---

## 5. Seed Your Existing 306 Questions & 10 Chapters

Once collections are imported, you can seed records in either of two ways:
1. **CSV / JSON import in Admin UI:** Open `questions` or `chapters` inside `/_/` and create/import rows directly.
2. **One-time admin script (Node.js):** Authenticate as your admin/superuser via `/api/collections/_superusers/auth-with-password` and `POST` each item to `/api/collections/questions/records` and `/api/collections/chapters/records`. Set `is_active: true` and `version: 1` on every record.

---

## 6. Deployment & Backups

| Hosting Pattern | Monthly Cost | Notes |
| :--- | :--- | :--- |
| **PocketHost** (managed PocketBase) | ~$6–$10/mo | Zero server ops; instant HTTPS & backups |
| **Fly.io / Railway** + persistent volume | ~$5–$7/mo | Mount `/pb_data` on a persistent volume so SQLite survives redeploys |
| **Small VPS (Hetzner / DigitalOcean)** | ~$4–$6/mo | PocketBase serves `pb_public/` + automatic Let's Encrypt HTTPS |

- **Automatic backups:** In `/_/` → **Settings → Backups**, enable daily scheduled ZIP backups of `pb_data` (and copy backups to S3/R2 or off-server storage).
- **Pre-v1.0 reminder:** Always test PocketBase upgrades on a copy of `pb_data` before updating production.
