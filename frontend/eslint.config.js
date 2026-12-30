import js from "@eslint/js";
import react from "eslint-plugin-react";
import hooks from "eslint-plugin-react-hooks";
import globals from "globals";

export default [
  { ignores: ["dist/**", "public/**"] },
  js.configs.recommended,
  {
    files: ["src/**/*.{js,jsx,mjs}"],
    plugins: { react, "react-hooks": hooks },
    languageOptions: { globals: globals.browser, parserOptions: { ecmaFeatures: { jsx: true } } },
    rules: { "react/jsx-uses-vars": "error", "react/jsx-uses-react": "error", "react/jsx-no-undef": "error", "react/jsx-key": "error",
             "react-hooks/rules-of-hooks": "error", "react-hooks/exhaustive-deps": "warn" },
  },
  { files: ["*.js", "scripts/**", "**/*.test.mjs"], languageOptions: { globals: globals.node } },
];
