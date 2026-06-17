export const scoreColor = (s) => {
  if (s >= 0.85) return "#4ADE80";
  if (s >= 0.7) return "#FFE600";
  return "#F97316";
};

export const scoreLabel = (s) => {
  if (s >= 0.85) return "Très pertinent";
  if (s >= 0.7) return "Pertinent";
  return "Partiellement pertinent";
};

export const flagEmoji = (pays) => {
  const flags = {
    maroc: "🇲🇦", tunisie: "🇹🇳", mali: "🇲🇱", sénégal: "🇸🇳",
    "burkina faso": "🇧🇫", niger: "🇳🇪", mauritanie: "🇲🇷",
    "côte d'ivoire": "🇨🇮", cameroun: "🇨🇲",
  };
  return flags[pays?.toLowerCase()] || "🌍";
};