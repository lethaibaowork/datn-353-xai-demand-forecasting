// Sổ tay ngắn để sinh viên ôn trước khi bảo vệ. Mỗi mục: công thức, ý nghĩa bằng lời, một ví dụ tính tay.
const SECTIONS = [
  {
    title: '1. WAPE: chỉ số sai số chính của đề tài',
    formula: 'WAPE = Σ |thực tế − dự báo| / Σ thực tế × 100%',
    meaning: 'Cứ 100 sản phẩm bán ra thì dự báo lệch bao nhiêu sản phẩm. Không bị vỡ khi có ngày bán 0, vì ta chỉ chia một lần cho tổng.',
    example: 'Ví dụ minh hoạ: thực tế 0, 4, 6 và dự báo 1, 3, 8. Tổng lệch = 1 + 1 + 2 = 4. WAPE = 4 / 10 = 40%.',
  },
  {
    title: '2. MAE và RMSE: lệch bao nhiêu sản phẩm mỗi ngày',
    formula: 'MAE = trung bình |e|        RMSE = √( trung bình e² )',
    meaning: 'MAE coi mọi lần lệch như nhau. RMSE bình phương trước nên phạt nặng những lần lệch lớn. RMSE cao hơn MAE nhiều nghĩa là có vài lần sai rất nặng.',
    example: 'Ví dụ minh hoạ: lệch 1, 1, 2 thì MAE = 1,33 và RMSE = √2 ≈ 1,41.',
  },
  {
    title: '3. MASE: có hơn cách đoán “giống hệt trước đây” không',
    formula: 'MASE = MAE của mô hình / MAE của cách đoán ngây thơ trên tập huấn luyện',
    meaning: 'Nhỏ hơn 1: tốt hơn cách đoán ngây thơ. Lớn hơn 1: thua cả cách đoán ngây thơ.',
    example: 'Nếu cách ngây thơ lệch 2,0 sp/ngày còn mô hình lệch 1,7 sp/ngày thì MASE = 0,85.',
  },
  {
    title: '4. sMAPE: vì sao không dùng làm chỉ số chính',
    formula: 'sMAPE = trung bình  2·|y − ŷ| / (|y| + |ŷ|) × 100%',
    meaning: 'Khi thực tế y = 0, chỉ cần dự báo ŷ > 0 (dù là 0,01) thì số hạng này bằng 200%. Dữ liệu bán lẻ từng ngày có rất nhiều ngày bán 0, nên sMAPE phạt oan.',
    example: 'y = 0, ŷ = 0,01: 2 × 0,01 / 0,01 = 2 = 200%.',
  },
  {
    title: '5. Syntetos–Boylan: chia 4 nhóm nhu cầu',
    formula: 'ADI = số ngày / số ngày có bán        CV² = (độ lệch chuẩn / trung bình)² của các ngày có bán',
    meaning: 'ADI < 1,32 và CV² < 0,49: Smooth.  ADI < 1,32 và CV² ≥ 0,49: Erratic.  ADI ≥ 1,32 và CV² < 0,49: Intermittent.  ADI ≥ 1,32 và CV² ≥ 0,49: Lumpy.',
    example: 'Một mã có bán 30 trong 90 ngày: ADI = 3, tức trung bình 3 ngày mới có một ngày bán, nên thuộc Intermittent hoặc Lumpy tuỳ CV².',
  },
  {
    title: '6. P10, P50, P90: dự báo kèm độ không chắc chắn',
    formula: 'P10 ≤ P50 ≤ P90',
    meaning: 'P50 là con số dự báo chính. P10 và P90 do hai mô hình phân vị học riêng: theo thiết kế, số thật nên thấp hơn P10 khoảng 10% số lần và cao hơn P90 khoảng 10% số lần.',
    example: 'P10 = 2, P50 = 6, P90 = 13: chuẩn bị cho khoảng 6 sản phẩm, nhưng ngày đông có thể cần tới 13.',
  },
  {
    title: '7. TreeSHAP với mô hình Tweedie: từ SHAP ra số sản phẩm',
    formula: 'mức nền + Σ SHAPᵢ = ln(dự báo)\nđóng góp của yếu tố i (sp) = L × SHAPᵢ,   với  L = (dự báo − e^nền) / (ln dự báo − nền)',
    meaning: 'Mô hình Tweedie tính trên thang log, nên SHAP cộng lại ra ln(dự báo) chứ chưa ra số sản phẩm. Nhân với L (trung bình logarit) thì các đóng góp cộng lại khớp đúng số sản phẩm và giữ nguyên dấu +/−.',
    example: 'Số thật của mã FOODS_1_004 tại TX_2, ngày 23/05/2016: nền 0,5169; tổng SHAP 1,4235; cộng lại 1,9404; e^1,9404 = 6,96 sản phẩm, đúng bằng dự báo.',
  },
  {
    title: '8. Tồn kho an toàn, điểm đặt hàng lại, lượng đề xuất nhập',
    formula: 'Dao động ngày σ_ngày = (ΣP90 − ΣP10) / (2 × 1,2816 × H)\nTồn an toàn   SS  = ⌈z × σ_ngày × √L⌉\nĐiểm đặt lại  ROP = ⌈d × L + SS⌉\nĐề xuất nhập  Q   = max(0, ⌈d × (L + H) + SS − tồn hiện tại⌉)',
    meaning: 'd: nhu cầu dự báo trung bình mỗi ngày. L: số ngày chờ hàng về. H: số ngày muốn đủ bán (7, 14 hoặc 28). σ_ngày: độ dao động mỗi ngày, ước lượng từ bề rộng trung bình của dải P10–P90 (dải 80% của phân phối chuẩn rộng 2 × 1,2816 lần độ lệch chuẩn), nên chọn H dài hơn không tự làm tồn an toàn phình lên. Đây là xấp xỉ: coi sai số các ngày gần chuẩn và độc lập. z: hệ số theo mức phục vụ (90% → 1,28; 95% → 1,64; 99% → 2,33). ⌈ ⌉ là làm tròn lên.',
    example: 'Ví dụ minh hoạ: d = 6, L = 4, H = 14, σ = 3, mức phục vụ 95%, tồn 20. SS = 1,64 × 3 × 2 ≈ 10. ROP = 24 + 10 = 34. Q = 6 × 18 + 10 − 20 = 98.',
  },
]

export default function FormulaHandbook() {
  return (
    <div className="handbook">
      {SECTIONS.map((s) => (
        <section key={s.title} className="card">
          <h3>{s.title}</h3>
          <pre>{s.formula}</pre>
          <p>{s.meaning}</p>
          <p className="example">{s.example}</p>
        </section>
      ))}
    </div>
  )
}
