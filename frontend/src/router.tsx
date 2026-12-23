import { lazy } from "react";
import { createBrowserRouter } from "react-router";
import { AppShell } from "./components/AppShell/AppShell";
import { NotFound } from "./components/NotFound/NotFound";
import { RequireAuth } from "./features/auth/RequireAuth";

// Each page is its own chunk: three.js and react-globe.gl load only with the home page.
const AccuracyPage = lazy(() =>
  import("./pages/AccuracyPage").then((m) => ({ default: m.AccuracyPage })),
);
const AdminPage = lazy(() =>
  import("./pages/AdminPage").then((m) => ({ default: m.AdminPage })),
);
const ClubPage = lazy(() =>
  import("./pages/ClubPage").then((m) => ({ default: m.ClubPage })),
);
const ClubsPage = lazy(() =>
  import("./pages/ClubsPage").then((m) => ({ default: m.ClubsPage })),
);
const EventPage = lazy(() =>
  import("./pages/EventPage").then((m) => ({ default: m.EventPage })),
);
const HomePage = lazy(() =>
  import("./pages/HomePage").then((m) => ({ default: m.HomePage })),
);
const JournalPage = lazy(() =>
  import("./pages/JournalPage").then((m) => ({ default: m.JournalPage })),
);
const LoginPage = lazy(() =>
  import("./pages/LoginPage").then((m) => ({ default: m.LoginPage })),
);
const ModerationPage = lazy(() =>
  import("./pages/ModerationPage").then((m) => ({ default: m.ModerationPage })),
);
const NightPage = lazy(() =>
  import("./pages/NightPage").then((m) => ({ default: m.NightPage })),
);
const PassesPage = lazy(() =>
  import("./pages/PassesPage").then((m) => ({ default: m.PassesPage })),
);
const RegisterPage = lazy(() =>
  import("./pages/RegisterPage").then((m) => ({ default: m.RegisterPage })),
);

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: "/", element: <HomePage /> },
      { path: "/passes", element: <PassesPage /> },
      { path: "/night", element: <NightPage /> },
      { path: "/clubs", element: <ClubsPage /> },
      { path: "/clubs/:id", element: <ClubPage /> },
      { path: "/events/:id", element: <EventPage /> },
      { path: "/accuracy", element: <AccuracyPage /> },
      { path: "/journal", element: <JournalPage /> },
      {
        path: "/admin",
        element: (
          <RequireAuth role="admin">
            <AdminPage />
          </RequireAuth>
        ),
      },
      {
        path: "/admin/moderation",
        element: (
          <RequireAuth role="admin">
            <ModerationPage />
          </RequireAuth>
        ),
      },
      { path: "/login", element: <LoginPage /> },
      { path: "/register", element: <RegisterPage /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
