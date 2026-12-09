import { createBrowserRouter } from "react-router";
import { AppShell } from "./components/AppShell/AppShell";
import { Placeholder } from "./pages/Placeholder";

const SOON = "Розділ ще в розробці.";

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: "/", element: <Placeholder title="Небо зараз" note={SOON} /> },
      { path: "/passes", element: <Placeholder title="Прольоти" note={SOON} /> },
      { path: "/night", element: <Placeholder title="Якість ночі" note={SOON} /> },
      { path: "/clubs", element: <Placeholder title="Клуби" note={SOON} /> },
      { path: "/journal", element: <Placeholder title="Журнал спостережень" note={SOON} /> },
      { path: "/admin", element: <Placeholder title="Адмін-панель" note={SOON} /> },
      { path: "*", element: <Placeholder title="Сторінку не знайдено" note="Перевірте адресу або поверніться на головну." /> },
    ],
  },
]);
