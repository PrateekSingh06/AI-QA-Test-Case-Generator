import React from "react";

export default function ErrorBanner({ banner, onDismiss }) {
  if (!banner?.message) return null;
  const isSuccess = banner.type === "success";

  return (
    <div
      className={`alert-banner ${isSuccess ? "success" : ""}`}
      role={isSuccess ? "status" : "alert"}
    >
      <div>
        <div className="alert-title">
          {isSuccess ? "Success" : banner.title || "Action Failed"}
        </div>
        <div>{banner.message}</div>
      </div>
      <button
        type="button"
        className="btn btn-ghost"
        onClick={onDismiss}
        aria-label="Dismiss notification"
      >
        ✕
      </button>
    </div>
  );
}
