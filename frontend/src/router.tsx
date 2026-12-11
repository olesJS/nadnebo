import { createBrowserRouter } from "react-router";
import { AppShell } from "./components/AppShell/AppShell";
import { RequireAuth } from "./features/auth/RequireAuth";
import { ClubPage } from "./pages/ClubPage";
import { ClubsPage } from "./pages/ClubsPage";
import { EventPage } from "./pages/EventPage";
import { HomePage } from "./pages/HomePage";
import { JournalPage } from "./pages/JournalPage";
import { LoginPage } from "./pages/LoginPage";
import { ModerationPage } from "./pages/ModerationPage";
import { NightPage } from "./pages/NightPage";
import { PassesPage } from "./pages/PassesPage";
import { Placeholder } from "./pages/Placeholder";
import { RegisterPage } from "./pages/RegisterPage";

const SOON = "Розділ ще в розробці.";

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
      { path: "/journal", element: <JournalPage /> },
      {
        path: "/admin",
        element: (
          <RequireAuth role="admin">
            <Placeholder title="Адмін-панель" note={SOON} />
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
      { path: "*", element: <Placeholder title="Сторінку не знайдено" note="Перевірте адресу або поверніться на головну." /> },
    ],
  },
]);
