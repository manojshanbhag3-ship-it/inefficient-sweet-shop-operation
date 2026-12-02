(() => {
  const role = document.body.dataset.role;
  const iframe = document.getElementById("app-frame");
  const iframeSource = iframe && (iframe.getAttribute("data-src") || iframe.getAttribute("src"));
  const header = document.querySelector("header");
  if (!role || !header) return;

  const style = document.createElement("style");
  style.textContent = `
    .auth-backdrop[hidden], .auth-notice[hidden], iframe[hidden] { display:none !important; }
    .auth-actions[hidden] { display:none !important; }
    .auth-actions { display:flex; align-items:center; gap:12px; }
    .auth-user { color:#53665e; font-size:13px; }
    .auth-button { border:0; border-radius:7px; padding:10px 15px; color:#fff; background:#256c58; font-weight:700; cursor:pointer; }
    .auth-button:hover { background:#1b5948; }
    .auth-notice { margin:28px auto; max-width:500px; padding:20px; border:1px solid #e6e9df; border-radius:10px; background:#fff; color:#193b37; line-height:1.6; }
    .auth-backdrop { position:fixed; inset:0; z-index:20; display:grid; place-items:center; padding:16px; background:#102a25b8; }
    .auth-dialog { width:min(100%,420px); padding:24px; border-radius:12px; background:#fff; color:#193b37; box-shadow:0 12px 36px #193b3726; }
    .auth-dialog h2 { margin:0 0 6px; font:700 24px Georgia,serif; }
    .auth-dialog p { margin:0 0 18px; color:#71817b; font-size:13px; }
    .auth-dialog label { display:block; margin:12px 0 6px; color:#53665e; font-size:12px; font-weight:700; }
    .auth-dialog input { width:100%; height:42px; padding:0 10px; border:1px solid #dfe5dc; border-radius:7px; font:inherit; }
    .auth-dialog button { font:inherit; }
    .auth-submit { width:100%; min-height:43px; margin-top:18px; border:0; border-radius:7px; color:#fff; background:#256c58; font-weight:700; cursor:pointer; }
    .auth-close { float:right; border:0; padding:3px 7px; background:transparent; color:#53665e; font-size:22px; cursor:pointer; }
    .auth-switch { margin-top:14px; border:0; padding:0; background:transparent; color:#256c58; font-size:13px; font-weight:700; cursor:pointer; }
    .auth-error { min-height:18px; margin-top:10px !important; color:#a33d2b !important; }
    .auth-error.auth-info { color:#256c58 !important; }
    @media(max-width:700px) { .auth-user { display:none; } .auth-button { padding:9px 11px; font-size:12px; } }
  `;
  document.head.appendChild(style);

  const actions = document.createElement("div");
  actions.className = "auth-actions";
  actions.innerHTML = '<span class="auth-user" aria-live="polite"></span><button class="auth-button" type="button"></button>';
  header.appendChild(actions);
  const userLabel = actions.querySelector(".auth-user");
  const authButton = actions.querySelector(".auth-button");

  const notice = document.createElement("div");
  notice.className = "auth-notice";
  notice.hidden = true;
  notice.setAttribute("role", "status");
  if (iframe) iframe.before(notice);

  const backdrop = document.createElement("div");
  backdrop.className = "auth-backdrop";
  backdrop.hidden = true;
  backdrop.innerHTML = `
    <section class="auth-dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title">
      <button class="auth-close" type="button" aria-label="Close sign in">&times;</button>
      <h2 id="auth-title"></h2>
      <p class="auth-description"></p>
      <form>
        <div class="auth-name-field" hidden><label for="auth-name">Your name</label><input id="auth-name" name="name" autocomplete="name" maxlength="100"></div>
        <label for="auth-email">Email</label><input id="auth-email" name="email" type="email" autocomplete="email" required maxlength="254">
        <label for="auth-password">Password</label><input id="auth-password" name="password" type="password" autocomplete="current-password" required minlength="12" maxlength="128">
        <button class="auth-submit" type="submit"></button>
        <p class="auth-error" aria-live="polite"></p>
      </form>
      <button class="auth-switch" type="button"></button>
    </section>`;
  document.body.appendChild(backdrop);

  const form = backdrop.querySelector("form");
  const nameField = backdrop.querySelector(".auth-name-field");
  const passwordInput = backdrop.querySelector("#auth-password");
  let registering = false;
  let currentUser = null;

  function setMode(isRegistering) {
    registering = role === "customer" && isRegistering;
    backdrop.querySelector("#auth-title").textContent =
      role === "shopkeeper" ? "Shopkeeper sign in" : (registering ? "Create your account" : "Customer sign in");
    backdrop.querySelector(".auth-description").textContent =
      role === "shopkeeper" ? "Sign in to open the shopkeeper desk." : "Sign in to Sugar Bliss, or create an account.";
    nameField.hidden = !registering;
    nameField.querySelector("input").required = registering;
    passwordInput.autocomplete = registering ? "new-password" : "current-password";
    passwordInput.minLength = registering ? 12 : 1;
    backdrop.querySelector(".auth-submit").textContent = registering ? "Create account" : "Sign in";
    const switchButton = backdrop.querySelector(".auth-switch");
    switchButton.hidden = role !== "customer";
    switchButton.textContent = registering ? "Already have an account? Sign in" : "New to Sugar Bliss? Create an account";
    const errorMessage = backdrop.querySelector(".auth-error");
    errorMessage.textContent = "";
    errorMessage.classList.remove("auth-info");
  }

  function openDialog() {
    setMode(false);
    backdrop.hidden = false;
    backdrop.querySelector("#auth-email").focus();
  }

  function closeDialog() {
    backdrop.hidden = true;
    form.reset();
  }

  async function loadSession() {
    try {
      const response = await fetch(`/api/auth/me?role=${encodeURIComponent(role)}`, { credentials: "same-origin" });
      if (!response.ok) throw new Error("Could not check the sign-in status.");
      const result = await response.json();
      currentUser = result.user;
      if (result.localTestMode) {
        actions.hidden = true;
        if (role === "shopkeeper" && iframe) {
          notice.hidden = true;
          iframe.hidden = false;
          iframe.src = iframeSource;
        }
        return;
      }
      actions.hidden = false;
      if (currentUser && currentUser.role === role) {
        userLabel.textContent = currentUser.name || currentUser.email;
        authButton.textContent = "Sign out";
        authButton.onclick = signOut;
        if (role === "shopkeeper" && iframe) {
          notice.hidden = true;
          iframe.hidden = false;
          iframe.src = iframeSource;
        }
      } else {
        userLabel.textContent = "";
        authButton.textContent = "Sign in";
        authButton.onclick = openDialog;
        if (role === "shopkeeper" && iframe) {
          iframe.hidden = true;
          iframe.src = "about:blank";
          notice.hidden = false;
          notice.textContent = "Sign in with the shopkeeper account to access this page.";
        }
      }
    } catch (error) {
      if (role === "shopkeeper" && iframe) {
        iframe.hidden = true;
        iframe.src = "about:blank";
        notice.hidden = false;
        notice.textContent = "Cannot check sign-in. Start the Sugar Bliss backend and verify the Supabase settings in .env.";
      }
      authButton.textContent = "Sign in";
      authButton.onclick = openDialog;
    }
  }

  async function signOut() {
    try {
      const response = await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
      if (!response.ok) throw new Error("Sign out failed.");
      currentUser = null;
      await loadSession();
    } catch (error) {
      window.alert(error.message);
    }
  }

  authButton.onclick = openDialog;
  backdrop.querySelector(".auth-close").addEventListener("click", closeDialog);
  backdrop.addEventListener("click", event => {
    if (event.target === backdrop) closeDialog();
  });
  backdrop.querySelector(".auth-switch").addEventListener("click", () => setMode(!registering));
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const submitButton = backdrop.querySelector(".auth-submit");
    const errorMessage = backdrop.querySelector(".auth-error");
    submitButton.disabled = true;
    errorMessage.textContent = "";
    errorMessage.classList.remove("auth-info");
    const payload = {
      email: form.elements.email.value.trim(),
      password: form.elements.password.value,
    };
    if (registering) payload.name = form.elements.name.value.trim();
    else payload.role = role;
    try {
      const response = await fetch(registering ? "/api/auth/register" : "/api/auth/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Sign in failed.");
      if (!result.user && result.message) {
        errorMessage.classList.add("auth-info");
        errorMessage.textContent = result.message;
        return;
      }
      closeDialog();
      await loadSession();
    } catch (error) {
      errorMessage.textContent = error.message || "Sign in failed. Please try again.";
    } finally {
      submitButton.disabled = false;
    }
  });

  if (role === "shopkeeper" && iframe) iframe.hidden = true;
  loadSession();
})();
