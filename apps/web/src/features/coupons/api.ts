import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Coupon } from "@/api/types";
import { api, unwrap } from "@/lib/api";

export const EMOJIS = [
  "🎟️",
  "💆",
  "🍜",
  "🧋",
  "🍰",
  "💋",
  "🤗",
  "🙏",
  "🎬",
  "🧹",
  "🍳",
  "🚗",
  "😤",
  "👑",
  "🎁",
  "🌙",
];

export function useCoupons() {
  return useQuery({ queryKey: ["coupons"], queryFn: () => unwrap(api.GET("/api/v1/coupons")) });
}

export function useCouponLogs() {
  return useQuery({
    queryKey: ["coupons", "logs"],
    queryFn: () => unwrap(api.GET("/api/v1/coupons/logs", { params: { query: { limit: 20 } } })),
  });
}

function useInv() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: ["coupons"] });
}

export function useCreateCoupon() {
  const inv = useInv();
  return useMutation({
    mutationFn: (body: { title: string; owner: "me" | "partner"; count: number; emoji: string }) =>
      unwrap(api.POST("/api/v1/coupons", { body })),
    onSuccess: inv,
  });
}

export function useUpdateCoupon() {
  const inv = useInv();
  return useMutation({
    mutationFn: ({
      id,
      ...body
    }: {
      id: string;
      title?: string;
      emoji?: string;
      count?: number;
      owner?: "me" | "partner";
    }) =>
      unwrap(
        api.PATCH("/api/v1/coupons/{coupon_id}", { params: { path: { coupon_id: id } }, body }),
      ),
    onSuccess: inv,
  });
}

export function useDeleteCoupon() {
  const inv = useInv();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/v1/coupons/{coupon_id}", { params: { path: { coupon_id: id } } })),
    onSuccess: inv,
  });
}

/** 使用一張：數量 -1、寫進紀錄、通知對方 */
export function useUseCoupon() {
  const inv = useInv();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.POST("/api/v1/coupons/{coupon_id}/use", { params: { path: { coupon_id: id } } })),
    onSuccess: inv,
  });
}

/** ＋ / −（只是修正數量，不寫紀錄）：先更新畫面（樂觀更新），伺服器回來再校正 */
export function useAdjustCoupon() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, delta }: { id: string; delta: number }) =>
      unwrap(
        api.POST("/api/v1/coupons/{coupon_id}/adjust", {
          params: { path: { coupon_id: id } },
          body: { delta },
        }),
      ),
    onMutate: async ({ id, delta }) => {
      await qc.cancelQueries({ queryKey: ["coupons"], exact: true });
      const prev = qc.getQueryData<Coupon[]>(["coupons"]);
      qc.setQueryData<Coupon[]>(["coupons"], (old) =>
        old?.map((c) => (c.id === id ? { ...c, count: Math.max(0, c.count + delta) } : c)),
      );
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev && qc.setQueryData(["coupons"], ctx.prev),
    onSettled: () => qc.invalidateQueries({ queryKey: ["coupons"] }),
  });
}
