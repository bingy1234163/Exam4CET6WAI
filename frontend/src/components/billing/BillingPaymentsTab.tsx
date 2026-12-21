"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, CreditCard, ExternalLink, QrCode, RotateCcw } from "lucide-react";
import { api } from "@/lib/api";
import type {
  PaymentEntitlement,
  PaymentOrder,
  PaymentPlan,
  PaymentProviderStatus,
} from "@/lib/types";

interface Props {
  isAdmin: boolean;
}

export function BillingPaymentsTab({ isAdmin }: Props) {
  const [plans, setPlans] = useState<PaymentPlan[]>([]);
  const [providers, setProviders] = useState<PaymentProviderStatus[]>([]);
  const [entitlement, setEntitlement] = useState<PaymentEntitlement>({
    plan_tier: "free",
    plan_expires_at: "",
    is_pro: false,
  });
  const [myOrders, setMyOrders] = useState<PaymentOrder[]>([]);
  const [activeOrder, setActiveOrder] = useState<PaymentOrder | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<"wechat" | "alipay">("wechat");

  const [adminOrders, setAdminOrders] = useState<PaymentOrder[]>([]);
  const [adminSummary, setAdminSummary] = useState<{
    total_orders: number;
    paid_orders: number;
    total_revenue_cny: number;
  } | null>(null);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [pRes, oRes] = await Promise.all([api.getPaymentPlans(), api.listMyPaymentOrders()]);
      setPlans(pRes.plans || []);
      setProviders(pRes.providers || []);
      setEntitlement(oRes.entitlement || pRes.entitlement);
      setMyOrders(oRes.orders || []);
      if (isAdmin) {
        const aRes = await api.adminListPaymentOrders();
        setAdminOrders(aRes.orders || []);
        setAdminSummary(aRes.summary);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load billing data.");
    }
  };

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAdmin]);

  const handleCheckout = async (planId: "pro_monthly" | "pro_season" | "pro_yearly") => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.createPaymentOrder({
        provider: selectedProvider,
        plan_id: planId,
        return_origin: typeof window !== "undefined" ? window.location.origin : "",
      });
      setActiveOrder(res.order);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Checkout failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSandboxPay = async (orderId: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.completeSandboxPayment(orderId);
      setActiveOrder(res.order);
      setEntitlement(res.entitlement);
      setNotice(`Payment confirmed (${res.order.out_trade_no}) — Pro plan activated!`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sandbox payment failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRefund = async (orderId: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminRefundPaymentOrder(orderId);
      setNotice(`Refunded order ${res.order.out_trade_no}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refund failed.");
    } finally {
      setBusy(false);
    }
  };

  const paidPlans = plans.filter((p) => p.amount_fen > 0) as Array<
    PaymentPlan & { id: "pro_monthly" | "pro_season" | "pro_yearly" }
  >;

  return (
    <div className="space-y-4 text-xs">
      {/* Current Plan Status */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3">
        <div className="flex items-center gap-2">
          <CreditCard className="h-4 w-4 text-indigo-600" />
          <div>
            <div className="font-bold text-slate-900">
              Current Plan:{" "}
              <span className="uppercase text-indigo-700">
                {entitlement.is_pro ? entitlement.plan_tier.replace("_", " ") : "Free"}
              </span>
            </div>
            {entitlement.is_pro && entitlement.plan_expires_at && (
              <div className="text-[11px] text-slate-600">
                Active until {entitlement.plan_expires_at.slice(0, 10)}
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          {(["wechat", "alipay"] as const).map((prov) => {
            const pinfo = providers.find((p) => p.provider === prov);
            const active = selectedProvider === prov;
            return (
              <button
                key={prov}
                type="button"
                onClick={() => setSelectedProvider(prov)}
                className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                  active
                    ? prov === "wechat"
                      ? "border-emerald-600 bg-emerald-600 text-white"
                      : "border-sky-600 bg-sky-600 text-white"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {prov === "wechat" ? "WeChat Pay 微信支付" : "Alipay 支付宝"}
                {pinfo && !pinfo.configured ? " (Sandbox)" : ""}
              </button>
            );
          })}
        </div>
      </div>

      {notice && (
        <div className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-emerald-800">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-700">
          {error}
        </div>
      )}

      {/* Paid Plans Grid */}
      <div className="grid gap-3 sm:grid-cols-3">
        {paidPlans.map((plan) => (
          <div
            key={plan.id}
            className={`flex flex-col justify-between rounded-xl border p-3.5 ${
              plan.id === "pro_season"
                ? "border-indigo-400 bg-indigo-50/30 shadow-xs"
                : "border-slate-200 bg-white"
            }`}
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-1">
                <span className="font-bold text-slate-900">{plan.name}</span>
                <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                  {plan.badge}
                </span>
              </div>
              <div className="text-xl font-extrabold text-slate-900">
                ¥{plan.price_cny}
                <span className="text-[11px] font-normal text-slate-500">
                  {" "}
                  / {plan.duration_days}d
                </span>
              </div>
              <ul className="space-y-1 text-[11px] text-slate-600">
                {plan.features.map((f) => (
                  <li key={f}>• {f}</li>
                ))}
              </ul>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleCheckout(plan.id)}
              className={`mt-3 w-full rounded-lg py-1.5 font-semibold text-white disabled:opacity-50 ${
                selectedProvider === "wechat"
                  ? "bg-emerald-600 hover:bg-emerald-700"
                  : "bg-sky-600 hover:bg-sky-700"
              }`}
            >
              Pay ¥{plan.price_cny} with {selectedProvider === "wechat" ? "WeChat" : "Alipay"}
            </button>
          </div>
        ))}
      </div>

      {/* Active Order Checkout Card */}
      {activeOrder && activeOrder.status === "pending" && (
        <div className="rounded-xl border border-amber-300 bg-amber-50/60 p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="font-bold text-slate-900">
              Pending {activeOrder.provider === "wechat" ? "WeChat Pay" : "Alipay"} Order:{" "}
              {activeOrder.out_trade_no}
            </div>
            <span className="rounded-full bg-amber-200 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-900">
              {activeOrder.mode} mode · ¥{activeOrder.price_cny}
            </span>
          </div>

          {activeOrder.provider === "wechat" ? (
            <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-white p-3">
              <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700">
                <QrCode className="h-10 w-10" />
              </div>
              <div className="min-w-0 flex-1 space-y-1">
                <div className="font-semibold text-slate-800">WeChat Pay Native QR Code</div>
                <div className="truncate font-mono text-[10px] text-slate-500">
                  {activeOrder.qr_code_url}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white p-3">
              <span className="font-semibold text-slate-800">Alipay Page Checkout Ready</span>
              <a
                href={activeOrder.checkout_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:underline"
              >
                Open Alipay Gateway <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          )}

          {activeOrder.mode === "sandbox" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleSandboxPay(activeOrder.id)}
              className="w-full rounded-lg bg-emerald-600 py-2 font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              Simulate Successful {activeOrder.provider === "wechat" ? "WeChat" : "Alipay"} Payment (Sandbox)
            </button>
          )}
        </div>
      )}

      {/* User Order History */}
      {myOrders.length > 0 && (
        <div className="space-y-1.5 border-t border-slate-200 pt-3">
          <div className="font-bold text-slate-700">Your Payment Orders ({myOrders.length})</div>
          <div className="space-y-1">
            {myOrders.slice(0, 6).map((o) => (
              <div
                key={o.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5"
              >
                <div>
                  <span className="font-semibold text-slate-800">{o.plan_name}</span> ·{" "}
                  <span className="uppercase text-slate-600">{o.provider}</span> · ¥{o.price_cny}
                  <div className="font-mono text-[10px] text-slate-500">{o.out_trade_no}</div>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                    o.status === "paid"
                      ? "bg-emerald-100 text-emerald-800"
                      : o.status === "refunded"
                        ? "bg-rose-100 text-rose-800"
                        : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {o.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Admin Orders & Revenue Summary */}
      {isAdmin && adminSummary && (
        <div className="space-y-2 border-t border-slate-200 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-slate-800">Admin Orders &amp; Revenue</span>
            <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 font-bold text-emerald-800">
              Revenue: ¥{adminSummary.total_revenue_cny} ({adminSummary.paid_orders}/
              {adminSummary.total_orders} paid)
            </span>
          </div>
          <div className="space-y-1.5">
            {adminOrders.slice(0, 10).map((o) => (
              <div
                key={o.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2"
              >
                <div>
                  <span className="font-semibold text-slate-800">{o.out_trade_no}</span> ·{" "}
                  <span className="uppercase">{o.provider}</span> · {o.plan_name} (¥{o.price_cny})
                </div>
                <div className="flex items-center gap-2">
                  <span className="uppercase font-semibold text-slate-600">{o.status}</span>
                  {o.status === "paid" && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleRefund(o.id)}
                      className="inline-flex items-center gap-1 rounded border border-rose-300 bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-700 hover:bg-rose-100"
                    >
                      <RotateCcw className="h-3 w-3" /> Refund
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
