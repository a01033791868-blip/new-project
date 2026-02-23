import "./globals.css";

export const metadata = {
  title: "가구 상권 분석 대시보드",
  description: "지역별 리빙/부동산 뉴스와 매출 데이터를 결합한 대시보드",
};

export default function RootLayout({ children }) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
