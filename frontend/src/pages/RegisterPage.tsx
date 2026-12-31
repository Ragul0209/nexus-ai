import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate } from "react-router";

import { AuthCard } from "../components/AuthCard";
import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { TextField } from "../components/TextField";
import { useAuth } from "../context/AuthContext";
import { register } from "../services/auth";

export function RegisterPage() {
  const { isLoggedIn, login } = useAuth();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const submit = useMutation({
    mutationFn: async () => {
      await register(username, email, password);
      await login(email, password);
    },
  });

  if (isLoggedIn) return <Navigate to="/" replace />;

  return (
    <AuthCard title="Create an account">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          submit.mutate();
        }}
      >
        <TextField
          label="Name"
          autoComplete="name"
          required
          maxLength={50}
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters"
          required
          minLength={8}
          maxLength={128}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <ErrorMessage error={submit.error} />
        <Button type="submit" className="w-full" disabled={submit.isPending}>
          {submit.isPending ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        Already registered?{" "}
        <Link to="/login" className="font-medium text-accent underline">
          Log in
        </Link>
      </p>
    </AuthCard>
  );
}
