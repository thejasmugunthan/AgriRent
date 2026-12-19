import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { AuthSession, AuthUser } from "@/types/marketplace";
import {
  fetchAuthMe,
  isOwnerUser,
  loginUser,
  logoutUser,
  registerUser,
  refreshSession,
} from "@/services/authApi";
import { getAccessToken, setAccessToken } from "@/services/httpClient";

const SESSION_FLAG_KEY = "agrirent_session";
const USER_CACHE_KEY = "agrirent_user";

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  loading: boolean;
  isAuthenticated: boolean;
  isOwner: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (payload: {
    firstName: string;
    lastName: string;
    email: string;
    phoneNumber?: string;
    password: string;
    role: "FARMER" | "OWNER";
  }) => Promise<AuthSession>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<AuthUser | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

// Read cached non-sensitive user metadata from localStorage if available.
export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthUser;
    return parsed && typeof parsed.userId === "number" ? parsed : null;
  } catch {
    return null;
  }
}

// Persist or clear non-sensitive user metadata and session flag in localStorage.
function persistUserCache(user: AuthUser | null): void {
  try {
    if (user) {
      localStorage.setItem(SESSION_FLAG_KEY, "1");
      localStorage.setItem(USER_CACHE_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(SESSION_FLAG_KEY);
      localStorage.removeItem(USER_CACHE_KEY);
    }
  } catch {
    // ignore storage restrictions
  }
}

// Provide reactive authentication state and actions across the application.
export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [user, setUser] = useState<AuthUser | null>(() => getStoredUser());
  const [accessToken, setTokenState] = useState<string | null>(() =>
    getAccessToken()
  );
  const [loading, setLoading] = useState<boolean>(() => {
    try {
      return localStorage.getItem(SESSION_FLAG_KEY) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    let mounted = true;
    let hasSession = false;
    try {
      hasSession = localStorage.getItem(SESSION_FLAG_KEY) === "1";
    } catch {
      hasSession = false;
    }

    if (!hasSession) {
      setLoading(false);
      return;
    }

    refreshSession()
      .then((session) => {
        if (!mounted) return;
        if (session?.user) {
          setUser(session.user);
          setTokenState(session.accessToken);
          persistUserCache(session.user);
        } else {
          setUser(null);
          setTokenState(null);
          persistUserCache(null);
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await loginUser({ email, password });
    setUser(session.user);
    setTokenState(session.accessToken);
    persistUserCache(session.user);
    return session.user;
  }, []);

  const register = useCallback(
    async (payload: {
      firstName: string;
      lastName: string;
      email: string;
      phoneNumber?: string;
      password: string;
      role: "FARMER" | "OWNER";
    }) => {
      const session = await registerUser(payload);
      if (session.accessToken && session.user.userId) {
        setUser(session.user);
        setTokenState(session.accessToken);
        persistUserCache(session.user);
      }
      return session;
    },
    []
  );

  const logout = useCallback(async () => {
    await logoutUser();
    setAccessToken(null);
    setUser(null);
    setTokenState(null);
    persistUserCache(null);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const session = await fetchAuthMe();
      setUser(session.user);
      setTokenState(session.accessToken || getAccessToken());
      persistUserCache(session.user);
      return session.user;
    } catch {
      return null;
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      loading,
      isAuthenticated: Boolean(user),
      isOwner: isOwnerUser(user),
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, accessToken, loading, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

// Access the authentication context and fallback safely if rendered standalone.
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (ctx) return ctx;

  const fallbackUser = getStoredUser();
  return {
    user: fallbackUser,
    accessToken: getAccessToken(),
    loading: false,
    isAuthenticated: Boolean(fallbackUser),
    isOwner: isOwnerUser(fallbackUser),
    login: async (email, password) => (await loginUser({ email, password })).user,
    register: registerUser,
    logout: logoutUser,
    refreshUser: async () => null,
  };
}
