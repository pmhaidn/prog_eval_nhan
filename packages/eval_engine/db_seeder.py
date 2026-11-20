# -*- coding: utf-8 -*-
"""
DATABASE SEEDER
Khởi tạo dữ liệu người dùng mẫu, nhiệm vụ lập trình thực nghiệm và bộ test cases chuẩn.
NCS Nguyễn Trọng Nhân
"""

import json
from .database import (
    SessionLocal, init_db, hash_password, User, ProgrammingTask, TestCaseModel, Submission
)


def seed_database():
    init_db()
    db = SessionLocal()
    try:
        # 1. Seed Users
        if not db.query(User).filter(User.username == "SPTH_SV_2026_01").first():
            db.add(User(
                id="SPTH_SV_2026_01",
                username="SPTH_SV_2026_01",
                full_name="Trần Văn Bình",
                role="student",
                password_hash=hash_password("student123")
            ))
        if not db.query(User).filter(User.username == "SPTH_SV_2026_02").first():
            db.add(User(
                id="SPTH_SV_2026_02",
                username="SPTH_SV_2026_02",
                full_name="Lê Thị Hoa",
                role="student",
                password_hash=hash_password("student123")
            ))
        if not db.query(User).filter(User.username == "gv_nhan").first():
            db.add(User(
                id="gv_nhan",
                username="gv_nhan",
                full_name="NCS. Nguyễn Trọng Nhân",
                role="instructor",
                password_hash=hash_password("instructor123")
            ))

        # 2. Seed Programming Tasks
        task1_id = "TASK_ALGO_BINARY_SEARCH_ROTATED"
        if not db.query(ProgrammingTask).filter(ProgrammingTask.id == task1_id).first():
            t1_std_tests = [
                {
                    "input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 0},
                    "expected_output": 4,
                    "edge_description": "Mẫu chuẩn LeetCode 33: Target nằm ở nửa sau"
                },
                {
                    "input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 3},
                    "expected_output": -1,
                    "edge_description": "Mẫu chuẩn: Target không tồn tại trong mảng"
                },
                {
                    "input_args": {"nums": [1], "target": 0},
                    "expected_output": -1,
                    "edge_description": "Mẫu chuẩn: Mảng 1 phần tử không khớp target"
                },
                {
                    "input_args": {"nums": [6, 7, 1, 2, 3, 4, 5], "target": 7},
                    "expected_output": 1,
                    "edge_description": "Mẫu chuẩn: Target nằm ở vị trí xoay cực đại"
                }
            ]

            t1_hints = [
                "Kiểm tra trường hợp mảng rỗng: nums = [], target = 5 -> Expected: -1",
                "Kiểm tra mảng chỉ có 1 phần tử trùng target: nums = [5], target = 5 -> Expected: 0",
                "Kiểm tra với các giá trị số âm: nums = [3, 4, -5, -2, -1], target = -2 -> Expected: 3",
                "Kiểm tra trường hợp mảng không bị xoay (vẫn tăng dần bình thường): nums = [1, 2, 3, 4, 5], target = 4 -> Expected: 3",
                "Kiểm tra phần tử biên đầu và cuối: nums = [5, 1, 2, 3, 4], target = 5 -> Expected: 0"
            ]

            t1_reference = """def search(nums: list, target: int) -> int:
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
            t1_boilerplate = """def search(nums: list, target: int) -> int:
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

            db.add(ProgrammingTask(
                id=task1_id,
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
                boilerplate_code=t1_boilerplate,
                reference_solution=t1_reference,
                standard_test_cases=json.dumps(t1_std_tests, ensure_ascii=False),
                edge_case_hints=json.dumps(t1_hints, ensure_ascii=False)
            ))

        # Task 2
        task2_id = "TASK_ARRAY_TWO_SUM"
        if not db.query(ProgrammingTask).filter(ProgrammingTask.id == task2_id).first():
            t2_std_tests = [
                {
                    "input_args": {"nums": [2, 7, 11, 15], "target": 9},
                    "expected_output": [0, 1],
                    "edge_description": "Mẫu chuẩn LeetCode 1: Cặp đầu tiên"
                },
                {
                    "input_args": {"nums": [3, 2, 4], "target": 6},
                    "expected_output": [1, 2],
                    "edge_description": "Mẫu chuẩn: Hai số ở vị trí giữa và cuối"
                },
                {
                    "input_args": {"nums": [3, 3], "target": 6},
                    "expected_output": [0, 1],
                    "edge_description": "Mẫu chuẩn: Hai số giống nhau"
                }
            ]
            t2_hints = [
                "Thử với số âm: nums = [-3, 4, 3, 90], target = 0 -> Expected: [0, 2]",
                "Thử với mảng chỉ có đúng 2 phần tử: nums = [1, 5], target = 6 -> Expected: [0, 1]",
                "Thử với giá trị cực trị âm và dương: nums = [-1000000, 1000000], target = 0 -> Expected: [0, 1]"
            ]
            t2_reference = """def two_sum(nums: list, target: int) -> list:
    seen = {}
    for i, num in enumerate(nums):
        diff = target - num
        if diff in seen:
            return [seen[diff], i]
        seen[num] = i
    return []
"""
            t2_boilerplate = """def two_sum(nums: list, target: int) -> list:
    \"\"\"
    Trả về chỉ số của 2 số trong nums có tổng bằng target.
    Độ phức tạp tối ưu: O(N) sử dụng Hash Map.
    \"\"\"
    # TODO: Sinh viên cài đặt thuật toán tìm kiếm cặp số bằng Hash Map O(N)
    pass
"""
            db.add(ProgrammingTask(
                id=task2_id,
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
                boilerplate_code=t2_boilerplate,
                reference_solution=t2_reference,
                standard_test_cases=json.dumps(t2_std_tests, ensure_ascii=False),
                edge_case_hints=json.dumps(t2_hints, ensure_ascii=False)
            ))

        db.commit()
    finally:
        db.close()
