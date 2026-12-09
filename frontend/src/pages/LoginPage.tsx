import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import { useLogin, useMe } from "../api/auth";
import styles from "../features/auth/AuthForm.module.css";
import { Field } from "../features/auth/Field";
import { safeNext } from "../features/auth/redirect";

const schema = z.object({
  email: z.email("Введіть коректний email"),
  password: z.string().min(1, "Введіть пароль").max(128, "Пароль задовгий"),
});

type FormValues = z.infer<typeof schema>;

export function LoginPage() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const me = useMe();
  const login = useLogin();
  const { register, handleSubmit, formState } = useForm<FormValues>({ resolver: zodResolver(schema) });

  if (me.data) return <Navigate to={next} replace />;

  const onSubmit = handleSubmit((values) => login.mutate(values, { onSuccess: () => navigate(next, { replace: true }) }));

  return (
    <section className={styles.page}>
      <div className="label">Обліковий запис</div>
      <h1 className={styles.title}>Вхід</h1>
      <form className={styles.form} onSubmit={onSubmit} noValidate>
        {login.error && (
          <div className={styles.formError} role="alert">
            {login.error.message}
          </div>
        )}
        <Field label="Email" type="email" autoComplete="email" error={formState.errors.email?.message} {...register("email")} />
        <Field
          label="Пароль"
          type="password"
          autoComplete="current-password"
          error={formState.errors.password?.message}
          {...register("password")}
        />
        <button type="submit" className={styles.submit} disabled={login.isPending}>
          {login.isPending ? "Входимо…" : "Увійти"}
        </button>
      </form>
      <p className={styles.alt}>
        Немає облікового запису? <Link to={`/register?next=${encodeURIComponent(next)}`}>Зареєструватися</Link>
      </p>
    </section>
  );
}
