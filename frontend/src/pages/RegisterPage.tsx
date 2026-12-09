import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import { useMe, useRegister } from "../api/auth";
import styles from "../features/auth/AuthForm.module.css";
import { Field } from "../features/auth/Field";
import { loginPath, safeNext } from "../features/auth/redirect";

// Mirrors backend RegisterIn: password 8..128, display_name 1..80 after trim.
const schema = z
  .object({
    display_name: z.string().trim().min(1, "Введіть ім'я").max(80, "Не більше 80 символів"),
    email: z.email("Введіть коректний email"),
    password: z.string().min(8, "Щонайменше 8 символів").max(128, "Не більше 128 символів"),
    password_repeat: z.string(),
  })
  .refine((v) => v.password === v.password_repeat, { path: ["password_repeat"], message: "Паролі не збігаються" });

type FormValues = z.infer<typeof schema>;

export function RegisterPage() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const me = useMe();
  const signUp = useRegister();
  const { register, handleSubmit, formState } = useForm<FormValues>({ resolver: zodResolver(schema) });

  if (me.data) return <Navigate to={next} replace />;

  const onSubmit = handleSubmit(({ display_name, email, password }) =>
    signUp.mutate({ display_name, email, password }, { onSuccess: () => navigate(next, { replace: true }) }),
  );

  const errors = formState.errors;
  return (
    <section className={styles.page}>
      <div className="label">Обліковий запис</div>
      <h1 className={styles.title}>Реєстрація</h1>
      <form className={styles.form} onSubmit={onSubmit} noValidate>
        {signUp.error && (
          <div className={styles.formError} role="alert">
            {signUp.error.message}
          </div>
        )}
        <Field label="Ім'я" autoComplete="nickname" error={errors.display_name?.message} {...register("display_name")} />
        <Field label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
        <Field
          label="Пароль"
          type="password"
          autoComplete="new-password"
          error={errors.password?.message}
          {...register("password")}
        />
        <Field
          label="Повторіть пароль"
          type="password"
          autoComplete="new-password"
          error={errors.password_repeat?.message}
          {...register("password_repeat")}
        />
        <button type="submit" className={styles.submit} disabled={signUp.isPending}>
          {signUp.isPending ? "Створюємо…" : "Зареєструватися"}
        </button>
      </form>
      <p className={styles.alt}>
        Уже є обліковий запис? <Link to={loginPath(next)}>Увійти</Link>
      </p>
    </section>
  );
}
