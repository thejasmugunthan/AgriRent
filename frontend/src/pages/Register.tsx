import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Lock, Mail, Phone, Tractor, User } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { isOwnerUser } from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";

// Render the AgriRent account registration page backed by /api/v1/auth/register.
export default function Register() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { register } = useAuth();

  const initialRole: "FARMER" | "OWNER" =
    searchParams.get("role") === "owner" ? "OWNER" : "FARMER";

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [role, setRole] = useState<"FARMER" | "OWNER">(initialRole);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Validate registration fields and submit account creation to FastAPI.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!firstName.trim() || !lastName.trim()) {
      setError("Please enter both your first and last name.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      const session = await register({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        email: email.trim(),
        phoneNumber: phoneNumber.trim() || undefined,
        password,
        role,
      });

      if (session.accessToken && session.user.userId) {
        if (isOwnerUser(session.user)) {
          navigate("/owner-dashboard");
        } else {
          navigate("/renter-dashboard");
        }
      } else {
        navigate("/login");
      }
    } catch (err) {
      setError(
        extractApiError(
          err,
          "Registration failed. Please verify your details and try again."
        )
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="agri-topo-ivory min-h-screen bg-agri-ivory px-4 py-12">
      <div className="mx-auto w-full max-w-2xl">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-agri-secondary transition-colors hover:text-agri-forest"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </button>

        <div className="rounded-xl border border-agri-border-strong bg-white p-8 shadow-card sm:p-10">
          <div className="mb-8 text-center">
            <div className="mb-4 flex justify-center">
              <BrandLogo variant="dark" />
            </div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
              Create Your AgriRent Account
            </h1>
            <p className="mt-1.5 text-sm text-agri-muted">
              Rent dependable equipment or list your agricultural machinery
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

          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <span className="mb-2.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                Account Type
              </span>
              <div className="grid gap-3 sm:grid-cols-2">
                <label
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition-colors ${
                    role === "FARMER"
                      ? "border-agri-forest bg-agri-ivory"
                      : "border-agri-border hover:border-agri-border-strong"
                  }`}
                >
                  <input
                    type="radio"
                    name="role"
                    value="FARMER"
                    checked={role === "FARMER"}
                    onChange={() => setRole("FARMER")}
                    className="mt-1 accent-agri-forest"
                  />
                  <div>
                    <p className="text-sm font-bold text-agri-ink">
                      Farmer / Renter
                    </p>
                    <p className="text-xs text-agri-muted">
                      Discover and book verified machinery
                    </p>
                  </div>
                </label>

                <label
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition-colors ${
                    role === "OWNER"
                      ? "border-agri-forest bg-agri-ivory"
                      : "border-agri-border hover:border-agri-border-strong"
                  }`}
                >
                  <input
                    type="radio"
                    name="role"
                    value="OWNER"
                    checked={role === "OWNER"}
                    onChange={() => setRole("OWNER")}
                    className="mt-1 accent-agri-forest"
                  />
                  <div>
                    <p className="text-sm font-bold text-agri-ink">
                      Equipment Owner
                    </p>
                    <p className="text-xs text-agri-muted">
                      List equipment and manage bookings
                    </p>
                  </div>
                </label>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="reg-first-name"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  First Name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-first-name"
                    type="text"
                    required
                    placeholder="Ravi"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-last-name"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Last Name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-last-name"
                    type="text"
                    required
                    placeholder="Kumar"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-email"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-email"
                    type="email"
                    required
                    placeholder="ravi@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-phone"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Phone Number
                </label>
                <div className="relative">
                  <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-phone"
                    type="tel"
                    placeholder="+91 9876543210"
                    value={phoneNumber}
                    onChange={(e) => setPhoneNumber(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-password"
                    type="password"
                    required
                    minLength={8}
                    placeholder="Minimum 8 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="reg-confirm"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
                  <input
                    id="reg-confirm"
                    type="password"
                    required
                    placeholder="Repeat password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory pl-10 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </div>
              </div>
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              <Tractor className="h-4 w-4" />
              {loading ? "Creating Account..." : "Create Account"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-agri-muted">
            Already registered?{" "}
            <Link
              to="/login"
              className="font-semibold text-agri-forest hover:underline"
            >
              Sign in here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
