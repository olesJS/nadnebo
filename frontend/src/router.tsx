import { createBrowserRouter } from "react-router";
import { AppShell } from "./components/AppShell/AppShell";
import { NotFound } from "./components/NotFound/NotFound";
import { RequireAuth } from "./features/auth/RequireAuth";
import { AccuracyPage } from "./pages/AccuracyPage";
import { AdminPage } from "./pages/AdminPage";
import { ClubPage } from "./pages/ClubPage";
import { ClubsPage } from "./pages/ClubsPage";
import { EventPage } from "./pages/EventPage";
import { HomePage } from "./pages/HomePage";
import { JournalPage } from "./pages/JournalPage";
import { LoginPage } from "./pages/LoginPage";
import { ModerationPage } from "./pages/ModerationPage";
import { NightPage } from "./pages/NightPage";
import { PassesPage } from "./pages/PassesPage";
import { RegisterPage } from "./pages/RegisterPage";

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
