import { createBrowserRouter } from "react-router";
import { AppShell } from "./components/AppShell/AppShell";
import { RequireAuth } from "./features/auth/RequireAuth";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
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
      { path: "/clubs", element: <Placeholder title="Клуби" note={SOON} /> },
      { path: "/journal", element: <Placeholder title="Журнал спостережень" note={SOON} /> },
      {
        path: "/admin",
        element: (
          <RequireAuth role="admin">
            <Placeholder title="Адмін-панель" note={SOON} />
          </RequireAuth>
        ),
      },
      { path: "/login", element: <LoginPage /> },
      { path: "/register", element: <RegisterPage /> },
      { path: "*", element: <Placeholder title="Сторінку не знайдено" note="Перевірте адресу або поверніться на головну." /> },
    ],
  },
]);
