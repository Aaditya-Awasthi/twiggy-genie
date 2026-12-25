"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { Cart } from "@/lib/types";

export function useCart(token: string, onUnauthorized: () => void) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [error, setError] = useState<string | null>(null);

  const guard = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setError(err instanceof Error ? err.message : "Cart error");
    },
    [onUnauthorized],
  );

  const refresh = useCallback(async () => {
    try {
      setCart(await api.cart(token));
      setError(null);
    } catch (err) {
      guard(err);
    }
  }, [token, guard]);

  const setQuantity = useCallback(
    async (dishId: string, quantity: number) => {
      try {
        setCart(await api.setQuantity(token, dishId, quantity));
        setError(null);
      } catch (err) {
        guard(err);
      }
    },
    [token, guard],
  );

  const clear = useCallback(async () => {
    try {
      setCart(await api.clearCart(token));
      setError(null);
    } catch (err) {
      guard(err);
    }
  }, [token, guard]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { cart, error, apply: setCart, refresh, setQuantity, clear };
}
