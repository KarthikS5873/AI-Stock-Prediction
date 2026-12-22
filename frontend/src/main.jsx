import { useState, useEffect } from "react";
import { cloud, configureCloud, cloudLogin, listenForChanges } from "./cloud";
import { PrivateFiles } from "./PrivateFiles";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Routes,
  Route,
  Navigate,
  Link,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  LayoutDashboard,
  Star,
  ChartCandlestick,
  Layers,
  Wallet,
  History,
  Settings,
  LogOut,
  ArrowRight,
  Activity,
} from "lucide-react";
import "@fontsource-variable/manrope";
import "@fontsource-variable/dm-sans";
import "./style.css";
import { api, Brand, useData, Load, Form, Card } from "./ui";
import { Home, Stocks, Stock, HistoryPage, Models } from "./markets";
import { Funds, Portfolio } from "./assets";

function Login({ enter }) {
  const [signup, set] = useState(false),
    [notice, show] = useState("");
  return (
    <main className="entry">
      <div className="art">
        <Brand />
        <div>
          <span className="eyebrow">INDIA / INVESTMENT RESEARCH</span>
          <h1>
            See the market
            <br />
            through your lens.
          </h1>
          <p>
            Explore Indian equities and mutual funds with your risk profile in
            view.
          </p>
        </div>
        <svg
          viewBox="0 0 800 460"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <circle cx="560" cy="186" r="112" fill="#ffcd86" />
          {Array.from({ length: 42 }, (_, i) => (
            <path
              key={i}
              d={
                "M-60 " +
                (165 + i * 7) +
                " C 240 " +
                (-120 + i * 16) +
                " 290 " +
                (580 - i * 6) +
                " 860 " +
                (10 + i * 8)
              }
              fill="none"
              stroke={i % 6 === 0 ? "#f8ffff" : "#86e9dc"}
              strokeWidth={i % 6 === 0 ? 2 : 1}
            />
          ))}
        </svg>
      </div>
      <div className="access">
        <div>
          <h2>{signup ? "Create your account" : "Welcome back"}</h2>
          <p>
            {signup
              ? "Start with your investor profile."
              : "Sign in to your investment workspace."}
          </p>
          <Form
            submit={async (body) => {
              if (cloud) {
                const session = await cloudLogin(signup, body);
                if (!session)
                  show(
                    "Check your inbox to confirm your email before signing in.",
                  );
                return;
              }
              let r = await api.post(
                signup ? "/auth/register" : "/auth/login",
                body,
              );
              if (r.token) enter(r.token);
              else
                show(
                  "Check your inbox to confirm your email before signing in.",
                );
            }}
            label={signup ? "Create account" : "Sign in"}
          >
            <label>
              Email address
              <input
                type="email"
                name="email"
                placeholder="you@example.com"
                required
                autoComplete="email"
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                minLength="10"
                maxLength="128"
                placeholder="At least 10 characters"
                required
                autoComplete={signup ? "new-password" : "current-password"}
              />
            </label>
          </Form>
          {cloud && !signup && (
            <details>
              <summary>Forgot password?</summary>
              <Form
                label="Send recovery email"
                submit={async ({ email }) => {
                  const { error } = await cloud.auth.resetPasswordForEmail(
                    email,
                    { redirectTo: location.origin },
                  );
                  if (error) throw error;
                  show("Check your inbox for a recovery link.");
                }}
              >
                <label>
                  Recovery email
                  <input type="email" name="email" required />
                </label>
              </Form>
            </details>
          )}
          {notice && <p role="status">{notice}</p>}
          <p>
            {signup ? "Already registered?" : "New to Folio?"}{" "}
            <button className="link" onClick={() => set(!signup)}>
              {signup ? "Sign in" : "Create account"}
            </button>
          </p>
        </div>
        <small>Research only · Investments can lose value</small>
      </div>
    </main>
  );
}
const questions = [
  [
    "When will you need the money?",
    "Within a year",
    "1–3 years",
    "3–5 years",
    "5–10 years",
    "After 10 years",
  ],
  [
    "How much of a temporary decline could you tolerate?",
    "None",
    "5%",
    "10%",
    "20%",
    "Over 20%",
  ],
  [
    "How many months of expenses do your savings cover?",
    "Under 1",
    "1–2",
    "3–5",
    "6–12",
    "Over 12",
  ],
  [
    "How stable is your income?",
    "Highly uncertain",
    "Variable",
    "Fairly stable",
    "Stable",
    "Very stable",
  ],
  [
    "What is your main objective?",
    "Preserve capital",
    "Regular income",
    "Balance",
    "Long-term growth",
    "High growth with high risk",
  ],
];
function Quiz({ refresh }) {
  const nav = useNavigate();
  return (
    <Card title="Your investment preferences">
      <p>
        Each answer scores 0–4 in the order shown. The sum is multiplied by
        five. This educational profile only changes research rankings.
      </p>
      <Form
        label="See risk profile"
        submit={async (v) => {
          await api.post("/profile/risk", {
            answers: questions.map((_, i) => Number(v[i])),
          });
          refresh();
          nav("/settings");
        }}
      >
        {questions.map(([q, ...choices], i) => (
          <label key={q}>
            {q}
            <select name={i} required defaultValue="">
              <option value="" disabled>
                Select one
              </option>
              {choices.map((c, j) => (
                <option key={j} value={j}>
                  {c}
                </option>
              ))}
            </select>
          </label>
        ))}
      </Form>
    </Card>
  );
}
function SettingsPage({ user, refresh }) {
  const history = useData("/profile/history");
  return (
    <div className="grid2">
      <Card title={user.risk.category + " · " + user.risk.score + "/100"}>
        <p>
          Conservative, Moderate, Balanced, Growth and Aggressive bands start at
          0, {user.cuts.join(", ")}.
        </p>
        <Link to="/risk">Retake questionnaire →</Link>
        <Load req={history}>
          {(h) =>
            h.map((r) => (
              <p key={r.id}>
                {r.created_at.slice(0, 10)} · {r.category} · {r.score}
              </p>
            ))
          }
        </Load>
      </Card>
      {cloud && <PrivateFiles avatar />}
      <Card title="Investor details">
        <p>{user.email}</p>
        <Form
          label="Save changes"
          submit={async (body) => {
            await api.patch("/profile", body);
            refresh();
          }}
        >
          <label>
            Display name
            <input
              name="name"
              defaultValue={user.name}
              maxLength={80}
              required
            />
          </label>
        </Form>
      </Card>
    </div>
  );
}
const links = [
  ["/", "Overview", LayoutDashboard],
  ["/picks", "Top picks", Star],
  ["/stocks", "NIFTY 50", ChartCandlestick],
  ["/funds", "Mutual funds", Layers],
  ["/portfolio", "Portfolio", Wallet],
  ["/history", "Predictions", History],
  ["/models", "Model health", Activity],
  ["/settings", "My profile", Settings],
];
function Workspace({ user, refresh, exit }) {
  const path = useLocation().pathname;
  const quiz = !user.risk || path === "/risk";
  return (
    <div className="shell">
      <aside>
        <Brand />
        <nav>
          {!quiz &&
            links.map(([to, title, Icon]) => (
              <NavLink key={to} to={to}>
                <Icon size={18} />
                {title}
              </NavLink>
            ))}
        </nav>
        <button onClick={exit}>
          <LogOut size={18} /> Sign out
        </button>
      </aside>
      <main className="desk">
        <header>
          <h1>
            {quiz
              ? "Risk questionnaire"
              : links.find((l) => l[0] === path)?.[1] || "Stock research"}
          </h1>
          {user.risk && (
            <Link to="/settings" className="profile">
              {user.name} · {user.risk.category}
            </Link>
          )}
        </header>
        {quiz ? (
          <Quiz refresh={refresh} />
        ) : (
          <Routes>
            <Route path="/" element={<Home user={user} />} />
            <Route path="/picks" element={<Stocks picks />} />
            <Route path="/stocks" element={<Stocks />} />
            <Route path="/stocks/:symbol" element={<Stock />} />
            <Route path="/funds" element={<Funds />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/models" element={<Models />} />
            <Route
              path="/settings"
              element={<SettingsPage user={user} refresh={refresh} />}
            />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        )}
        <footer>
          Educational research only. Forecasts can be wrong. Capital is at risk.
        </footer>
      </main>
    </div>
  );
}
function App() {
  const [token, set] = useState(cloud ? null : sessionStorage.token);
  const [recovering, recover] = useState(false);
  const [ready, markReady] = useState(!cloud);
  useEffect(() => {
    if (!cloud) return;
    const { data } = cloud.auth.onAuthStateChange((event, session) => {
      if (event === "PASSWORD_RECOVERY") recover(true);
      if (event === "SIGNED_OUT") recover(false);
      set(session?.user.id);
      markReady(true);
    });
    return () => data.subscription.unsubscribe();
  }, []);
  useEffect(() => listenForChanges(token), [token]);
  if (!ready) return <main className="desk">Restoring your session…</main>;
  if (recovering)
    return (
      <main className="desk">
        <Card title="Reset password">
          <Form
            label="Update password"
            submit={async ({ password }) => {
              const { error } = await cloud.auth.updateUser({ password });
              if (error) throw error;
              recover(false);
            }}
          >
            <label>
              New password
              <input
                name="password"
                type="password"
                autoComplete="new-password"
                minLength="10"
                required
              />
            </label>
          </Form>
        </Card>
      </main>
    );
  if (!token)
    return (
      <Login
        enter={(v) => {
          sessionStorage.token = v;
          set(v);
        }}
      />
    );
  return <SignedIn key={token} />;
}
function SignedIn() {
  const req = useData("/profile");
  return (
    <Load req={req}>
      {(u) => (
        <Workspace
          user={u}
          refresh={req.retry}
          exit={async () => {
            if (cloud) {
              const { error } = await cloud.auth.signOut({ scope: "local" });
              if (error) alert(error.message);
              return;
            }
            try {
              await api.post("/auth/logout");
            } finally {
              sessionStorage.removeItem("token");
              location.replace("/");
            }
          }}
        />
      )}
    </Load>
  );
}
const root = createRoot(document.getElementById("root"));
configureCloud()
  .then(() =>
    root.render(
      <BrowserRouter>
        <App />
      </BrowserRouter>,
    ),
  )
  .catch((error) =>
    root.render(
      <main className="desk">
        <p role="alert">{error.message}</p>
        <button onClick={() => location.reload()}>Retry</button>
      </main>,
    ),
  );
