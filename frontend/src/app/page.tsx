import ChatPanel from "@/components/chat/ChatPanel";
import Header from "@/components/Header";
import MainPanel from "@/components/MainPanel";
import StatusBanner from "@/components/StatusBanner";
import { AppStateProvider } from "@/lib/app-context";

export default function Page() {
  return (
    <AppStateProvider>
      <main className="flex h-screen w-screen flex-col bg-slate-100 p-4">
        <Header />
        <StatusBanner />
        <div className="flex min-h-0 flex-1 gap-4">
          <section className="min-w-0 flex-[7]">
            <MainPanel />
          </section>
          <section className="flex min-w-[360px] flex-[3] min-h-0">
            <ChatPanel />
          </section>
        </div>
      </main>
    </AppStateProvider>
  );
}
