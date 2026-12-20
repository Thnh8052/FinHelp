import React, { useId } from "react";

/* The brand mark looks the same in both themes, so these colours are fixed on purpose (the marker keeps `npm run test:theme` quiet). */
const BRAND = {
  blue1: "#2563EB", // theme-ok
  blue2: "#1D4ED8", // theme-ok
  sky: "#0284C7", // theme-ok
  sparkLight: "#FDE047", // theme-ok
  sparkDark: "#F59E0B", // theme-ok
  rim: "rgba(255,255,255,0.2)", // theme-ok
  trend: "#93C5FD", // theme-ok
};

interface FinHelpLogoProps {
  size?: "sm" | "md" | "lg" | "xl";
  showText?: boolean;
  className?: string;
  /** Makes the logo a button (keyboard focus, Enter / Space); `label` then names what it does. */
  onClick?: () => void;
  label?: string;
}

export const FinHelpLogo: React.FC<FinHelpLogoProps> = ({
  size = "md",
  showText = true,
  className = "",
  onClick,
  label,
}) => {
  const sizeMap = {
    sm: { icon: 30, font: "text-[16.5px]", gap: "gap-2.5" },
    md: { icon: 36, font: "text-[18.5px]", gap: "gap-3" },
    lg: { icon: 44, font: "text-[22px]", gap: "gap-3.5" },
    xl: { icon: 52, font: "text-[26px]", gap: "gap-4" },
  };

  const uid = useId();
  const blueGradId = `${uid}-blue`;
  const sparkGradId = `${uid}-spark`;
  const glassGradId = `${uid}-glass`;
  const currentSize = sizeMap[size] || sizeMap.md;

  const Tag = onClick ? "button" : "div";
  return (
    <Tag
      {...(onClick ? { type: "button" as const, onClick, "aria-label": label } : {})}
      className={`inline-flex items-center ${currentSize.gap} select-none ${
        onClick ? "cursor-pointer hover:opacity-95 transition-opacity bg-transparent border-0 p-0 text-inherit" : ""
      } ${className}`}
    >
      {/* Dynamic FinHelp SVG Emblem */}
      <svg
        width={currentSize.icon}
        height={currentSize.icon}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="flex-shrink-0"
      >
        <defs>
          {/* Main Gradient */}
          <linearGradient id={blueGradId} x1="2" y1="2" x2="38" y2="38" gradientUnits="userSpaceOnUse">
            <stop stopColor={BRAND.blue1} />
            <stop offset="0.6" stopColor={BRAND.blue2} />
            <stop offset="1" stopColor={BRAND.sky} />
          </linearGradient>

          {/* Accent Glow */}
          <linearGradient id={sparkGradId} x1="25" y1="6" x2="35" y2="16" gradientUnits="userSpaceOnUse">
            <stop stopColor={BRAND.sparkLight} />
            <stop offset="1" stopColor={BRAND.sparkDark} />
          </linearGradient>

          {/* Glass Overlay */}
          <linearGradient id={glassGradId} x1="0" y1="0" x2="40" y2="20" gradientUnits="userSpaceOnUse">
            <stop stopColor="white" stopOpacity="0.25" />
            <stop offset="1" stopColor="white" stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {/* Squircle Background */}
        <rect width="40" height="40" rx="11" fill={`url(#${blueGradId})`} />
        <rect width="40" height="40" rx="11" fill={`url(#${glassGradId})`} stroke={BRAND.rim} strokeWidth="1" />

        {/* Ascending Financial Columns (Balance / Income Bars) */}
        <path
          d="M8 29V23C8 22.4477 8.44772 22 9 22H11C11.5523 22 12 22.4477 12 23V29C12 29.5523 11.5523 30 11 30H9C8.44772 30 8 29.5523 8 29Z"
          fill="white"
          fillOpacity="0.75"
        />
        <path
          d="M14 29V18C14 17.4477 14.4477 17 15 17H17C17.5523 17 18 17.4477 18 18V29C18 29.5523 17.5523 30 17 30H15C14.4477 30 14 29.5523 14 29Z"
          fill="white"
          fillOpacity="0.88"
        />
        <path
          d="M20 29V13C20 12.4477 20.4477 12 21 12H23C23.5523 12 24 12.4477 24 13V29C24 29.5523 23.5523 30 23 30H21C20.4477 30 20 29.5523 20 29Z"
          fill="white"
        />

        {/* Upward Growth Trendline */}
        <path
          d="M7 23.5L14 17.5L20 20L30 9.5"
          stroke={BRAND.trend}
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {/* AI Insight Sparkle (✦) at the Summit */}
        <path
          d="M30 6.5L30.8 9.5L34 10.3L30.8 11.1L30 14L29.2 11.1L26 10.3L29.2 9.5L30 6.5Z"
          fill={`url(#${sparkGradId})`}
        />
      </svg>

      {/* Brand Name Typography */}
      {showText && (
        <div className="flex flex-col leading-none">
          <div className={`font-extrabold tracking-tight ${currentSize.font} font-sans`}>
            <span className="text-fg">Fin</span>
            <span className="text-accent-text">Help</span>
          </div>
        </div>
      )}
    </Tag>
  );
};

export default FinHelpLogo;
