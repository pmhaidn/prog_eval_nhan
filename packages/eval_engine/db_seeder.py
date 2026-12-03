# -*- coding: utf-8 -*-
"""
DATABASE SEEDER
* NỘI DUNG (bài toán, test chuẩn công khai/ẩn, gợi ý) luôn được seed/cập nhật.
* Tài khoản quản trị: tạo từ biến môi trường ADMIN_USERNAME / ADMIN_PASSWORD (nếu chưa có).
* Người dùng mẫu (sinh viên/giảng viên demo) CHỈ khi SEED_DEMO_DATA=1. Mật khẩu demo lấy từ
  DEMO_USER_PASSWORD hoặc sinh ngẫu nhiên và in ra log một lần.
NCS Nguyễn Trọng Nhân
"""

import json
import logging
import os
import secrets

from packages.common import config
from packages.common.security import hash_password
from .database import SessionLocal, init_db, User, ProgrammingTask

log = logging.getLogger(__name__)

TASK1_ID = "TASK_ALGO_BINARY_SEARCH_ROTATED"
TASK2_ID = "TASK_ARRAY_TWO_SUM"

_T1_REFERENCE = """def search(nums: list, target: int) -> int:
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
"""

_T1_BOILERPLATE = """def search(nums: list, target: int) -> int:
    \"\"\"
    Tìm chỉ số của target trong mảng nums bị xoay vòng.
    Trả về -1 nếu không tìm thấy target.
    Yêu cầu độ phức tạp thời gian: O(log N).
    \"\"\"
    # TODO: Sinh viên cài đặt thuật toán tìm kiếm nhị phân cải tiến tại đây
    # Gợi ý Sư phạm:
    # 1. Khởi tạo con trỏ left = 0, right = len(nums) - 1
    # 2. Thu hẹp phạm vi tìm kiếm dựa trên nửa mảng đã được sắp xếp
    pass
"""

_T2_REFERENCE = """def two_sum(nums: list, target: int) -> list:
    seen = {}
    for i, num in enumerate(nums):
        diff = target - num
        if diff in seen:
            return [seen[diff], i]
        seen[num] = i
    return []
"""

_T2_BOILERPLATE = """def two_sum(nums: list, target: int) -> list:
    \"\"\"
    Trả về chỉ số của 2 số trong nums có tổng bằng target.
    Độ phức tạp tối ưu: O(N) sử dụng Hash Map.
    \"\"\"
    # TODO: Sinh viên cài đặt thuật toán tìm kiếm cặp số bằng Hash Map O(N)
    pass
"""


def _tasks():
    return [
        dict(
            id=TASK1_ID,
            title="Tìm kiếm phần tử trong mảng số nguyên đã sắp xếp bị xoay vòng (Search in Rotated Sorted Array)",
            slug="search-in-rotated-sorted-array",
            category="Thuật toán Tìm kiếm (Binary Search)",
            difficulty="Medium",
            function_name="search",
            description=(
                "Cho một mảng số nguyên `nums` ban đầu được sắp xếp tăng dần với các giá trị phân biệt. "
                "Mảng này bị xoay tại một điểm chốt k không xác định (ví dụ `[0,1,2,4,5,6,7]` có thể bị xoay thành `[4,5,6,7,0,1,2]`). "
                "Cho trước số nguyên `target`. Hãy viết hàm `search(nums, target)` trả về chỉ số (index) của `target` trong mảng. "
                "Nếu không tồn tại, trả về -1.\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(log N).\n"
                "- Bắt buộc sinh viên tự thiết kế tối thiểu 02 Test Case Biên (Edge Cases) bao phủ các tình huống đặc biệt."
            ),
            input_format="nums: List[int], target: int",
            output_format="int (chỉ số của target hoặc -1)",
            constraints="0 <= len(nums) <= 5000; -10^4 <= nums[i] <= 10^4; các giá trị trong nums là duy nhất.",
            boilerplate_code=_T1_BOILERPLATE,
            reference_solution=_T1_REFERENCE,
            standard_test_cases=[
                {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 0}, "expected_output": 4,
                 "edge_description": "Mẫu chuẩn LeetCode 33: Target nằm ở nửa sau"},
                {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 3}, "expected_output": -1,
                 "edge_description": "Mẫu chuẩn: Target không tồn tại trong mảng"},
                {"input_args": {"nums": [1], "target": 0}, "expected_output": -1, "hidden": True,
                 "edge_description": "Ẩn: Mảng 1 phần tử không khớp target"},
                {"input_args": {"nums": [6, 7, 1, 2, 3, 4, 5], "target": 7}, "expected_output": 1, "hidden": True,
                 "edge_description": "Ẩn: Target nằm ở vị trí xoay cực đại"},
                {"input_args": {"nums": [3, 1], "target": 1}, "expected_output": 1, "hidden": True,
                 "edge_description": "Ẩn: Mảng 2 phần tử bị xoay"},
                {"input_args": {"nums": [5, 1, 3], "target": 5}, "expected_output": 0, "hidden": True,
                 "edge_description": "Ẩn: Target ở phần tử đầu"},
                {"input_args": {"nums": list(range(2500, 5000)) + list(range(0, 2500)), "target": 2499},
                 "expected_output": 4999, "hidden": True, "is_complexity_test": True, "time_budget_ms": 5.0,
                 "edge_description": "Ẩn: Kiểm thử hiệu năng O(log N) với N = 5000"},
            ],
            edge_case_hints=[
                "Kiểm tra trường hợp mảng rỗng: nums = [], target = 5 -> Expected: -1",
                "Kiểm tra mảng chỉ có 1 phần tử trùng target: nums = [5], target = 5 -> Expected: 0",
                "Kiểm tra với các giá trị số âm: nums = [3, 4, -5, -2, -1], target = -2 -> Expected: 3",
                "Kiểm tra trường hợp mảng không bị xoay (vẫn tăng dần bình thường): nums = [1, 2, 3, 4, 5], target = 4 -> Expected: 3",
                "Kiểm tra phần tử biên đầu và cuối: nums = [5, 1, 2, 3, 4], target = 5 -> Expected: 0",
            ],
            hint_outline={
                "concept": [
                    "Nếu bỏ qua yêu cầu O(log N), cách đơn giản nhất để tìm target là gì? Vì sao cách đó chưa đạt yêu cầu?",
                    "Khi cắt mảng xoay vòng tại vị trí giữa, ít nhất một nửa luôn có tính chất gì?",
                    "Làm sao biết target có thể nằm trong nửa đã sắp xếp hay không chỉ bằng hai phép so sánh?",
                ],
                "algorithm": [
                    "Giữ hai chỉ số biên trái và phải của vùng tìm kiếm.",
                    "Lặp khi vùng tìm kiếm còn phần tử: lấy vị trí giữa; nếu phần tử giữa bằng target thì trả về vị trí đó.",
                    "So sánh phần tử ở biên trái với phần tử giữa để biết nửa nào đang tăng dần liên tục.",
                    "Nếu target nằm trong khoảng giá trị của nửa tăng dần đó thì thu hẹp về nửa đó, ngược lại chuyển sang nửa còn lại.",
                    "Khi vùng tìm kiếm rỗng mà chưa thấy target thì trả về -1.",
                ],
                "debug": [
                    "Phép so sánh xác định nửa đã sắp xếp có dùng dấu <= hay < ? Thử với mảng 2 phần tử [3, 1].",
                    "Khoảng kiểm tra target có bao gồm đúng hai đầu mút (đầu mở hay đóng) không?",
                    "Mảng rỗng có làm chỉ số biên phải trở thành -1 và vòng lặp vẫn an toàn không?",
                ],
            },
        ),
        dict(
            id=TASK2_ID,
            title="Tìm cặp số có tổng bằng Target trong mảng (Two Sum Problem)",
            slug="two-sum-problem",
            category="Cấu trúc Dữ liệu & Hash Map",
            difficulty="Easy",
            function_name="two_sum",
            description=(
                "Cho mảng số nguyên `nums` và một số nguyên `target`. "
                "Hãy tìm hai chỉ số `[i, j]` sao cho `nums[i] + nums[j] == target` và `i != j`.\n"
                "Mỗi đầu vào đảm bảo có đúng một lời giải duy nhất và không được dùng một phần tử hai lần."
            ),
            input_format="nums: List[int], target: int",
            output_format="List[int] chứa 2 chỉ số [index1, index2]",
            constraints="2 <= len(nums) <= 10^4; -10^9 <= nums[i] <= 10^9; -10^9 <= target <= 10^9",
            boilerplate_code=_T2_BOILERPLATE,
            reference_solution=_T2_REFERENCE,
            standard_test_cases=[
                {"input_args": {"nums": [2, 7, 11, 15], "target": 9}, "expected_output": [0, 1],
                 "edge_description": "Mẫu chuẩn LeetCode 1: Cặp đầu tiên"},
                {"input_args": {"nums": [3, 2, 4], "target": 6}, "expected_output": [1, 2],
                 "edge_description": "Mẫu chuẩn: Hai số ở vị trí giữa và cuối"},
                {"input_args": {"nums": [3, 3], "target": 6}, "expected_output": [0, 1], "hidden": True,
                 "edge_description": "Ẩn: Hai số giống nhau"},
                {"input_args": {"nums": [0, 4, 3, 0], "target": 0}, "expected_output": [0, 3], "hidden": True,
                 "edge_description": "Ẩn: Hai số 0"},
                {"input_args": {"nums": list(range(1, 3001)), "target": 5999},
                 "expected_output": [2998, 2999], "hidden": True, "is_complexity_test": True, "time_budget_ms": 40.0,
                 "edge_description": "Ẩn: Kiểm thử hiệu năng O(N) với N = 3000"},
            ],
            edge_case_hints=[
                "Thử với số âm: nums = [-3, 4, 3, 90], target = 0 -> Expected: [0, 2]",
                "Thử với mảng chỉ có đúng 2 phần tử: nums = [1, 5], target = 6 -> Expected: [0, 1]",
                "Thử với giá trị cực trị âm và dương: nums = [-1000000, 1000000], target = 0 -> Expected: [0, 1]",
            ],
            hint_outline={
                "concept": [
                    "Với mỗi phần tử, 'phần bù' cần tìm để đạt target là giá trị nào?",
                    "Duyệt mọi cặp tốn bao nhiêu phép so sánh khi mảng có 10^4 phần tử?",
                    "Cấu trúc dữ liệu nào cho phép kiểm tra 'đã từng gặp giá trị này chưa' trong thời gian gần như hằng số?",
                ],
                "algorithm": [
                    "Chuẩn bị một bảng tra (từ điển) rỗng ánh xạ giá trị -> chỉ số đã gặp.",
                    "Duyệt mảng từ trái sang phải, mỗi bước tính phần bù = target trừ giá trị hiện tại.",
                    "Nếu phần bù đã có trong bảng tra thì trả về cặp chỉ số [chỉ số của phần bù, chỉ số hiện tại].",
                    "Nếu chưa có thì ghi giá trị hiện tại cùng chỉ số của nó vào bảng tra rồi đi tiếp.",
                ],
                "debug": [
                    "Bạn ghi giá trị hiện tại vào bảng tra TRƯỚC hay SAU khi kiểm tra phần bù? Thử với nums = [3, 3], target = 6.",
                    "Thứ tự hai chỉ số trả về đã đúng yêu cầu đầu ra chưa?",
                    "Hàm có dùng cùng một phần tử hai lần khi target bằng hai lần một giá trị không?",
                ],
            },
        ),
    ]


def seed_content(db) -> None:
    for spec in _tasks():
        values = dict(spec)
        values["standard_test_cases"] = json.dumps(spec["standard_test_cases"], ensure_ascii=False)
        values["edge_case_hints"] = json.dumps(spec["edge_case_hints"], ensure_ascii=False)
        values["hint_outline"] = json.dumps(spec["hint_outline"], ensure_ascii=False)
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == spec["id"]).first()
        if task is None:
            db.add(ProgrammingTask(**values))
        else:
            for k, v in values.items():
                setattr(task, k, v)


def bootstrap_admin(db) -> None:
    username = (os.getenv("ADMIN_USERNAME") or "").strip()
    password = os.getenv("ADMIN_PASSWORD") or ""
    if not username or not password:
        return
    if db.query(User).filter(User.username == username).first():
        return
    db.add(User(id=username, username=username, full_name=os.getenv("ADMIN_FULL_NAME", "Quản trị hệ thống"),
                role="admin", password_hash=hash_password(password), is_active=True))
    log.info("Bootstrapped admin account '%s' from environment.", username)


def seed_demo_users(db) -> None:
    password = os.getenv("DEMO_USER_PASSWORD") or secrets.token_urlsafe(9)
    created = []
    for uid, name, role in [("SPTH_SV_2026_01", "Sinh viên demo 01", "student"),
                            ("SPTH_SV_2026_02", "Sinh viên demo 02", "student"),
                            ("gv_demo", "Giảng viên demo", "instructor")]:
        if not db.query(User).filter(User.username == uid).first():
            db.add(User(id=uid, username=uid, full_name=name, role=role,
                        password_hash=hash_password(password), must_change_password=True))
            created.append(uid)
    if created and not os.getenv("DEMO_USER_PASSWORD"):
        log.warning("SEED_DEMO_DATA=1: demo accounts %s created with temporary password: %s", created, password)


def seed_database():
    init_db()
    db = SessionLocal()
    try:
        seed_content(db)
        bootstrap_admin(db)
        if config.seed_demo_enabled():
            seed_demo_users(db)
        db.commit()
    finally:
        db.close()
