/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_BOT_USERNAME?: string;
  readonly VITE_STORE_PHONE?: string;
  readonly VITE_STORE_ADDRESS?: string;
  readonly VITE_STORE_HOURS?: string;
  readonly VITE_STORE_INSTAGRAM?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
