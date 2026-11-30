import clsx from "clsx";
import { useState, type FormEvent } from "react";
import type { Coupon, User } from "@/api/types";
import { PlusIcon } from "@/components/icons";
import { PageHeader } from "@/components/PageHeader";
import { Sheet } from "@/components/Sheet";
import { timeAgo } from "@/lib/date";
import { useOnline } from "@/lib/online";
import { useUsers } from "@/lib/users";
import {
  EMOJIS,
  useAdjustCoupon,
  useCouponLogs,
  useCoupons,
  useCreateCoupon,
  useDeleteCoupon,
  useUpdateCoupon,
  useUseCoupon,
} from "./api";

/** 券：各自手上有幾張什麼券，＋ − 調整數量 */
export function CouponsPage() {
  const { data: coupons = [], isLoading } = useCoupons();
  const { me, partner } = useUsers();
  const [editing, setEditing] = useState<Coupon | "new" | null>(null);
  const [newOwner, setNewOwner] = useState<"me" | "partner">("partner");

  const sections: { user: User | null; label: string; owner: "me" | "partner" }[] = [
    { user: me, label: "我手上的券", owner: "me" },
    { user: partner, label: `${partner?.display_name ?? "對方"}手上的券`, owner: "partner" },
  ];

  return (
    <>
      <PageHeader
        title="券"
        action={
          <button
            className="btn-primary size-10 rounded-full p-0"
            aria-label="新增券"
            onClick={() => {
              setNewOwner("partner");
              setEditing("new");
            }}
          >
            <PlusIcon />
          </button>
        }
      />
      {isLoading && <p className="py-10 text-center text-stone-400">載入中…</p>}
      {sections.map(({ user, label, owner }) => {
        const list = coupons.filter((c) => c.owner_id === user?.id);
        const total = list.reduce((a, c) => a + c.count, 0);
        return (
          <section key={owner} className="mb-6">
            <div className="mb-2 flex items-center gap-2">
              <span className="size-2.5 rounded-full" style={{ background: user?.color }} />
              <h2 className="font-semibold">{label}</h2>
              <span className="text-sm text-stone-400">共 {total} 張</span>
            </div>
            {list.length === 0 ? (
              <button
                className="w-full rounded-2xl border-2 border-dashed border-stone-200 py-5 text-sm text-stone-400 dark:border-stone-700"
                onClick={() => {
                  setNewOwner(owner);
                  setEditing("new");
                }}
              >
                {owner === "me" ? "還沒有券" : "送她一張券吧 🎁"}
              </button>
            ) : (
              <ul className="space-y-2">
                {list.map((c) => (
                  <CouponRow key={c.id} coupon={c} onEdit={() => setEditing(c)} />
                ))}
              </ul>
            )}
          </section>
        );
      })}
      <RecentLogs />
      <Sheet
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={editing === "new" ? "新增券" : "編輯券"}
      >
        {editing !== null && (
          <CouponForm
            key={editing === "new" ? `new-${newOwner}` : editing.id}
            coupon={editing === "new" ? null : editing}
            defaultOwner={newOwner}
            onDone={() => setEditing(null)}
          />
        )}
      </Sheet>
    </>
  );
}

function CouponRow({ coupon: c, onEdit }: { coupon: Coupon; onEdit: () => void }) {
  const adjust = useAdjustCoupon();
  const use = useUseCoupon();
  const online = useOnline();
  const small =
    "flex size-7 items-center justify-center rounded-full bg-stone-100 text-base text-stone-500 dark:bg-stone-700 dark:text-stone-300";
  return (
    <li className={clsx("card flex items-center gap-2 py-3", c.count === 0 && "opacity-60")}>
      <button
        className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
        onClick={onEdit}
        aria-label={`編輯 ${c.title}`}
      >
        <span className="text-3xl">{c.emoji}</span>
        <span className="min-w-0 truncate font-medium">{c.title}</span>
      </button>
      <div className="flex items-center gap-1" title="修正數量（不會寫進紀錄）">
        <button
          className={small}
          aria-label={`${c.title} 減少`}
          disabled={!online || c.count === 0}
          onClick={() => adjust.mutate({ id: c.id, delta: -1 })}
        >
          −
        </button>
        <span
          className="w-8 text-center text-xl font-bold tabular-nums"
          aria-label={`${c.title} 數量`}
        >
          {c.count}
        </span>
        <button
          className={small}
          aria-label={`${c.title} 增加`}
          disabled={!online}
          onClick={() => adjust.mutate({ id: c.id, delta: 1 })}
        >
          ＋
        </button>
      </div>
      <button
        className="btn-primary ml-1 px-3 py-1.5 text-sm"
        disabled={!online || c.count === 0 || use.isPending}
        aria-label={`使用 ${c.title}`}
        onClick={() => confirm(`使用 1 張「${c.title}」？`) && use.mutate(c.id)}
      >
        使用
      </button>
    </li>
  );
}

function CouponForm({
  coupon,
  defaultOwner,
  onDone,
}: {
  coupon: Coupon | null;
  defaultOwner: "me" | "partner";
  onDone: () => void;
}) {
  const { me, partner } = useUsers();
  const create = useCreateCoupon();
  const update = useUpdateCoupon();
  const del = useDeleteCoupon();
  const online = useOnline();
  const [title, setTitle] = useState(coupon?.title ?? "");
  const [emoji, setEmoji] = useState(coupon?.emoji ?? "🎟️");
  const [count, setCount] = useState(coupon?.count ?? 1);
  const [owner, setOwner] = useState<"me" | "partner">(
    coupon ? (coupon.owner_id === me?.id ? "me" : "partner") : defaultOwner,
  );
  const error = create.error ?? update.error ?? del.error;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const body = { title: title.trim(), emoji, count, owner };
    if (coupon) await update.mutateAsync({ id: coupon.id, ...body });
    else await create.mutateAsync(body);
    onDone();
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <input
        className="input text-lg"
        required
        maxLength={50}
        placeholder="例如：按摩券"
        autoFocus={!coupon}
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        aria-label="券的名稱"
      />
      <div>
        <span className="label">圖示</span>
        <div className="grid grid-cols-8 gap-1">
          {EMOJIS.map((e) => (
            <button
              type="button"
              key={e}
              onClick={() => setEmoji(e)}
              className={clsx(
                "rounded-xl py-1.5 text-2xl",
                emoji === e ? "bg-brand-100 ring-2 ring-brand-400 dark:bg-brand-500/20" : "",
              )}
            >
              {e}
            </button>
          ))}
        </div>
      </div>
      <div>
        <span className="label">誰手上的</span>
        <div className="flex gap-2">
          {(
            [
              ["me", me],
              ["partner", partner],
            ] as const
          ).map(([k, u]) => (
            <button
              type="button"
              key={k}
              onClick={() => setOwner(k)}
              className={clsx(
                "flex flex-1 items-center justify-center gap-1.5 rounded-xl py-2 text-sm ring-2",
                owner === k ? "font-semibold" : "opacity-60 ring-transparent",
              )}
              style={{
                background: (u?.color ?? "#ccc") + "26",
                ...(owner === k ? { ["--tw-ring-color" as string]: u?.color } : {}),
              }}
            >
              <span className="size-2.5 rounded-full" style={{ background: u?.color }} />
              {k === "me" ? `我（${u?.display_name ?? ""}）` : (u?.display_name ?? "對方")}
            </button>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-between">
        <span className="label mb-0">數量</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="flex size-10 items-center justify-center rounded-full bg-stone-100 text-xl dark:bg-stone-700"
            onClick={() => setCount((n) => Math.max(0, n - 1))}
            aria-label="數量減少"
          >
            −
          </button>
          <input
            type="number"
            min={0}
            max={999}
            className="input w-20 text-center text-xl font-bold"
            value={count}
            onChange={(e) => setCount(Math.max(0, Math.min(999, Number(e.target.value) || 0)))}
            aria-label="數量"
          />
          <button
            type="button"
            className="flex size-10 items-center justify-center rounded-full bg-brand-100 text-xl text-brand-600 dark:bg-brand-500/20"
            onClick={() => setCount((n) => Math.min(999, n + 1))}
            aria-label="數量增加"
          >
            ＋
          </button>
        </div>
      </div>
      {error && <p className="text-sm text-red-500">{error.message}</p>}
      <div className="flex gap-2">
        {coupon && (
          <button
            type="button"
            className="btn-ghost text-red-500"
            disabled={!online || del.isPending}
            onClick={async () => {
              if (confirm(`刪除「${coupon.title}」？`)) {
                await del.mutateAsync(coupon.id);
                onDone();
              }
            }}
          >
            刪除
          </button>
        )}
        <button
          className="btn-primary flex-1"
          disabled={!online || create.isPending || update.isPending}
        >
          {coupon ? "儲存" : owner === "partner" ? "送出 🎁" : "新增"}
        </button>
      </div>
    </form>
  );
}

function RecentLogs() {
  const { data = [] } = useCouponLogs();
  const { byId } = useUsers();
  if (!data.length) return null;
  const text = (l: (typeof data)[number]) => {
    const by = byId.get(l.by_user)?.display_name ?? "?";
    const owner = byId.get(l.owner_id)?.display_name ?? "?";
    if (l.action === "created")
      return `${by} 新增了 ${l.delta} 張「${l.title}」${l.owner_id === l.by_user ? "" : `給 ${owner}`}`;
    return l.owner_id === l.by_user
      ? `${by} 使用了 1 張「${l.title}」`
      : `${by} 幫 ${owner} 記錄使用 1 張「${l.title}」`;
  };
  return (
    <section>
      <h2 className="mb-2 font-semibold">最近紀錄</h2>
      <p className="-mt-1 mb-2 text-xs text-stone-400">
        只記錄「使用」和「新增」；＋ − 是修正數量，不會出現在這裡
      </p>
      <ul className="card divide-y divide-black/5 p-0 text-sm dark:divide-white/10">
        {data.map((l) => (
          <li key={l.id} className="flex items-center gap-2 px-4 py-2.5">
            <span>{l.emoji}</span>
            <span className="min-w-0 flex-1 truncate">{text(l)}</span>
            <span className="shrink-0 text-xs text-stone-400">{timeAgo(l.created_at)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
