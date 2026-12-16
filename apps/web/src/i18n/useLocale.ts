import { useLocation } from "react-router-dom";

import { localeFromPath, type Locale } from "./index";

export function useLocale(): Locale {
  return localeFromPath(useLocation().pathname);
}
