import { Link } from "react-router";
import shared from "../../features/clubs/clubs.module.css";
import styles from "./NotFound.module.css";

type Kind = "page" | "club" | "event" | "observation";

const TEXTS: Record<Kind, { title: string; note: string; more?: { to: string; label: string } }> = {
  page: {
    title: "Сторінку не знайдено",
    note: "Такої адреси немає. Можливо, посилання застаріло або в ньому помилка.",
  },
  club: {
    title: "Клуб не знайдено",
    note: "Клуб видалено, або в адресі помилка. Усі чинні клуби — у списку.",
    more: { to: "/clubs", label: "Клуби" },
  },
  event: {
    title: "Подію не знайдено",
    note: "Подію скасовано й видалено, або в адресі помилка. Події клубів — на сторінках клубів.",
    more: { to: "/clubs", label: "Клуби" },
  },
  observation: {
    title: "Запис не знайдено",
    note: "Запис уже видалено. Оновіть журнал, щоб побачити актуальний список.",
    more: { to: "/journal", label: "Журнал" },
  },
};

type Props = { kind?: Kind; compact?: boolean };

/** «Not found» screen (DESIGN.md: what happened + what to do). `compact` is an inline notice. */
export function NotFound({ kind = "page", compact = false }: Props) {
  const text = TEXTS[kind];
  const links = (
    <nav className={styles.links} aria-label="Куди перейти">
      <Link to="/" className={shared.button}>
        На головну
      </Link>
      <Link to="/passes" className={shared.button}>
        Прольоти
      </Link>
      {text.more && (
        <Link to={text.more.to} className={shared.button}>
          {text.more.label}
        </Link>
      )}
    </nav>
  );

  if (compact) {
    return (
      <div className={styles.compact} role="alert">
        <p className={styles.note}>
          <b>{text.title}.</b> {text.note}
        </p>
        {links}
      </div>
    );
  }
  return (
    <section className={styles.screen}>
      <div className="label">Помилка 404</div>
      <h1 className={styles.title}>{text.title}</h1>
      <p className={styles.note}>{text.note}</p>
      {links}
    </section>
  );
}
