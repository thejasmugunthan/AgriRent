import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Lock, Mail } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { isOwnerUser } from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";

// Render the AgriRent sign-in page backed by FastAPI /api/v1/auth/login.
export default function Login() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const redirectTo = searchParams.get("redirect");

  // Submit credentials to FastAPI auth and route based on user role.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!email.trim() || !password) {
      setError("Please enter both your email address and password.");
      return;
    }

    setLoading(true);
    try {
      const signedInUser = await login(email.trim(), password);
      if (redirectTo && redirectTo.startsWith("/")) {
        navigate(redirectTo);
      } else if (isOwnerUser(signedInUser)) {
        navigate("/owner-dashboard");
      } else {
        navigate("/renter-dashboard");
      }
    } catch (err) {
      setError(
        extractApiError(err, "Unable to sign in. Please check your credentials.")
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="agri-topo-ivory flex min-h-screen flex-col justify-center bg-agri-ivory px-4 py-12">
      <div className="mx-auto w-full max-w-md">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-agri-secondary transition-colors hover:text-agri-forest"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </button>

        <div className="rounded-xl border border-agri-border-strong bg-white p-8 shadow-card">
          <div className="mb-8 text-center">
            <div className="mb-4 flex justify-center">
              <BrandLogo variant="dark" />
            </div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink">
              Welcome Back
            </h1>
            <p className="mt-1.5 text-sm text-agri-muted">
              Sign in to manage bookings, listings, and messages
            </p>
          </div>

          {error ? (
            <div
              role="alert"
              className="mb-6 rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm font-medium text-[#a8322d]"
            >
              {error}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label
                htmlFor="login-email"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  placeholder="farmer@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3.5 text-sm text-agri-ink transition-colors focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3.5 text-sm text-agri-ink transition-colors focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                />
              </div>
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              {loading ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-agri-muted">
            New to AgriRent?{" "}
            <Link
              to="/register"
              className="font-semibold text-agri-forest hover:underline"
            >
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
