import { Route, Routes } from "react-router-dom";

import { Home } from "@/pages/Home";
import { NotFound } from "@/pages/NotFound";

import { Layout } from "./Layout";

export function App() {
  return (
    <Routes>
      <Route path="/en" element={<Layout lang="en" />}>
        <Route index element={<Home />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route path="/" element={<Layout lang="el" />}>
        <Route index element={<Home />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
