import { dateVi, num } from '../../format.js'

/** Câu hỏi của tab này: khi mô hình sai nặng nhất, chuyện gì đã xảy ra? */
export default function FailureCases({ data }) {
  const cases = data.failure_cases
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h3>{cases.length} lần mô hình dự báo sai nặng nhất</h3>
          <p className="muted">Lấy từ 28 ngày kiểm thử cuối, mô hình {data.model_labels[data.best_model_name] ?? data.best_model_name}. Trình bày để Hội đồng thấy giới hạn thật, không giấu.</p>
        </div>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Mã hàng – cửa hàng</th><th>Ngày</th><th>Nhóm nhu cầu</th>
              <th className="right">Thực tế bán</th><th className="right">Mô hình đoán</th><th className="right">Lệch</th>
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={`${c.sku_store_id}-${c.date}`}>
                <td>{c.sku_store_id}</td>
                <td>{dateVi(c.date)}</td>
                <td>{data.regime_labels[c.demand_regime] ?? c.demand_regime}</td>
                <td className="right"><b>{num(c.actual)}</b></td>
                <td className="right">{num(c.predicted, 1)}</td>
                <td className="right">{num(c.abs_error, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="explain-box soft">
        <p><b>Cách trả lời khi bị hỏi “vì sao sai nhiều vậy?”</b></p>
        <ul>
          <li>Mô hình chỉ nhìn thấy lịch sử bán, lịch và giá. Một đơn mua sỉ bất chợt hay một sự kiện địa phương không nằm trong dữ liệu thì không mô hình nào trong đề tài đoán trước được.</li>
          <li>Mô hình học giá trị kỳ vọng (trung bình có điều kiện), nên có xu hướng đoán thấp ở những đỉnh bán hiếm gặp.</li>
          <li>Vì vậy Dashboard luôn hiển thị dải P10–P90 và tồn kho an toàn, thay vì chỉ một con số dự báo.</li>
        </ul>
        <p className="muted">Ba ý trên là cách diễn giải hợp lý. Dữ liệu M5 không ghi nguyên nhân của từng đỉnh bán, nên không khẳng định được nguyên nhân cụ thể cho từng dòng.</p>
      </div>
    </div>
  )
}
