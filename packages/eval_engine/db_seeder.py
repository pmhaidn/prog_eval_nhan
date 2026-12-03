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
TASK3_ID = "TASK_DP_CLIMB_STAIRS"
TASK4_ID = "TASK_DP_MAX_SUBARRAY"
TASK5_ID = "TASK_DP_HOUSE_ROBBER"
TASK6_ID = "TASK_ARRAY_SUBARRAY_SUM_K"
TASK7_ID = "TASK_CP_ARRAY_SUM_STDIO"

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
                "Cho một dãy số nguyên `nums` ban đầu được sắp xếp tăng dần với các giá trị phân biệt, "
                "sau đó bị xoay tại một điểm chốt k không xác định (ví dụ dãy `0 1 2 4 5 6 7` có thể xoay thành `4 5 6 7 0 1 2`). "
                "Hãy cài đặt hàm `search(nums, target)` trả về chỉ số (index, đánh số từ 0) của `target` trong dãy; nếu không tồn tại, trả về `-1`.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Dòng 1: Dãy số nguyên `nums` (các phần tử cách nhau bởi dấu cách; để trống nếu mảng rỗng).\n"
                "- Dòng 2: Số nguyên `target` cần tìm.\n\n"
                "**Ví dụ:**\n"
                "- Input:\n```\n4 5 6 7 0 1 2\n0\n```\n"
                "- Output: `4`\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(log N).\n"
                "- Bắt buộc tự thiết kế tối thiểu 02 Test Case Biên (Edge Cases)."
            ),
            input_format="nums: List[int], target: int — Dòng 1: dãy nums; Dòng 2: target",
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
                "Mảng rỗng — Dòng 1: (trống) | Dòng 2: 5 → Output: -1",
                "Mảng 1 phần tử trùng target — Dòng 1: 5 | Dòng 2: 5 → Output: 0",
                "Giá trị âm — Dòng 1: 3 4 -5 -2 -1 | Dòng 2: -2 → Output: 3",
                "Mảng không bị xoay — Dòng 1: 1 2 3 4 5 | Dòng 2: 4 → Output: 3",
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
                "Cho dãy số nguyên `nums` và một số nguyên `target`. "
                "Hãy tìm hai chỉ số `[i, j]` (`i != j`) sao cho `nums[i] + nums[j] == target`. "
                "Mỗi đầu vào đảm bảo có đúng một lời giải duy nhất.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Dòng 1: Dãy số nguyên `nums` cách nhau bởi dấu cách.\n"
                "- Dòng 2: Số nguyên `target`.\n\n"
                "**Ví dụ:**\n"
                "- Input:\n```\n2 7 11 15\n9\n```\n"
                "- Output: `[0, 1]`\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(N) bằng Hash Map."
            ),
            input_format="nums: List[int], target: int — Dòng 1: dãy nums; Dòng 2: target",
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
                "Có số âm — Dòng 1: -3 4 3 90 | Dòng 2: 0 → Output: [0, 2]",
                "Đúng 2 phần tử — Dòng 1: 1 5 | Dòng 2: 6 → Output: [0, 1]",
                "Cực trị âm/dương — Dòng 1: -1000000 1000000 | Dòng 2: 0 → Output: [0, 1]",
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
        dict(
            id=TASK3_ID,
            title="Đếm số cách leo cầu thang (Climbing Stairs)",
            slug="climbing-stairs",
            category="Quy hoạch động (Dynamic Programming)",
            difficulty="Easy",
            function_name="climb_stairs",
            description=(
                "Một cầu thang có `n` bậc. Mỗi bước bạn có thể leo `1` hoặc `2` bậc. "
                "Hãy tính tổng số cách khác nhau để leo lên tới đỉnh cầu thang.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Một dòng duy nhất chứa số nguyên dương `n`.\n\n"
                "**Ví dụ:**\n"
                "- Input: `3`\n"
                "- Output: `3`\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(N), bộ nhớ O(1).\n"
                "- Thiết kế tối thiểu 02 Test Case Biên (ví dụ n = 1, n = 2, n lớn)."
            ),
            input_format="n: int — 1 dòng chứa số nguyên n",
            output_format="int (số cách leo cầu thang)",
            constraints="1 <= n <= 45",
            boilerplate_code=(
                "def climb_stairs(n: int) -> int:\n"
                "    # TODO: Cài đặt quy hoạch động O(N) thời gian, O(1) bộ nhớ\n"
                "    pass\n"
            ),
            reference_solution=(
                "def climb_stairs(n: int) -> int:\n"
                "    if n <= 2:\n"
                "        return max(1, n)\n"
                "    a, b = 1, 2\n"
                "    for _ in range(3, n + 1):\n"
                "        a, b = b, a + b\n"
                "    return b\n"
            ),
            standard_test_cases=[
                {"input_args": {"n": 2}, "expected_output": 2, "edge_description": "Mẫu chuẩn: 2 bậc"},
                {"input_args": {"n": 3}, "expected_output": 3, "edge_description": "Mẫu chuẩn: 3 bậc"},
                {"input_args": {"n": 1}, "expected_output": 1, "hidden": True, "edge_description": "Ẩn: Biên n=1"},
                {"input_args": {"n": 10}, "expected_output": 89, "hidden": True, "edge_description": "Ẩn: n=10"},
                {"input_args": {"n": 30}, "expected_output": 1346269, "hidden": True, "is_complexity_test": True,
                 "time_budget_ms": 5.0, "edge_description": "Ẩn: Kiểm thử O(N) với n=30 (tránh đệ quy thô)"},
            ],
            edge_case_hints=[
                "Biên nhỏ nhất — Input: 1 → Output: 1",
                "Input: 5 → Output: 8",
                "Giá trị lớn — Input: 20 → Output: 10946",
            ],
            hint_outline={
                "concept": ["Để đứng ở bậc thứ i, bước ngay trước đó bạn có thể xuất phát từ những bậc nào?"],
                "algorithm": ["Khởi tạo f(1)=1, f(2)=2 và cập nhật cuốn chiếu f(i)=f(i-1)+f(i-2)."],
                "debug": ["Kiểm tra lại giá trị trả về khi n=1 và n=2; tránh đệ quy không nhớ gây quá thời gian."],
            },
        ),
        dict(
            id=TASK4_ID,
            title="Tổng mảng con liên tiếp lớn nhất (Maximum Subarray – Kadane)",
            slug="maximum-subarray-kadane",
            category="Quy hoạch động (Dynamic Programming)",
            difficulty="Medium",
            function_name="max_subarray",
            description=(
                "Cho dãy số nguyên `nums` (có thể chứa số âm). Hãy tìm một đoạn con liên tiếp (chứa ít nhất 1 phần tử) "
                "có tổng lớn nhất và trả về tổng đó.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Một dòng duy nhất chứa dãy số nguyên `nums` cách nhau bởi dấu cách.\n\n"
                "**Ví dụ:**\n"
                "- Input: `-2 1 -3 4 -1 2 1 -5 4`\n"
                "- Output: `6` (tương ứng đoạn `4 -1 2 1`)\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(N) bằng thuật toán Kadane."
            ),
            input_format="nums: List[int] — 1 dòng chứa dãy số nguyên",
            output_format="int (tổng lớn nhất)",
            constraints="1 <= len(nums) <= 10^4; -10^4 <= nums[i] <= 10^4",
            boilerplate_code=(
                "def max_subarray(nums: list) -> int:\n"
                "    # TODO: Cài đặt thuật toán Kadane O(N)\n"
                "    pass\n"
            ),
            reference_solution=(
                "def max_subarray(nums: list) -> int:\n"
                "    cur = best = nums[0]\n"
                "    for x in nums[1:]:\n"
                "        cur = max(x, cur + x)\n"
                "        best = max(best, cur)\n"
                "    return best\n"
            ),
            standard_test_cases=[
                {"input_args": {"nums": [-2, 1, -3, 4, -1, 2, 1, -5, 4]}, "expected_output": 6,
                 "edge_description": "Mẫu chuẩn LeetCode 53"},
                {"input_args": {"nums": [5, 4, -1, 7, 8]}, "expected_output": 23,
                 "edge_description": "Mẫu chuẩn: Mảng dương chiếm ưu thế"},
                {"input_args": {"nums": [-3, -2, -5, -1]}, "expected_output": -1, "hidden": True,
                 "edge_description": "Ẩn: Toàn số âm"},
                {"input_args": {"nums": [1]}, "expected_output": 1, "hidden": True,
                 "edge_description": "Ẩn: 1 phần tử"},
                {"input_args": {"nums": [1] * 3000}, "expected_output": 3000, "hidden": True,
                 "is_complexity_test": True, "time_budget_ms": 40.0,
                 "edge_description": "Ẩn: Kiểm thử hiệu năng O(N) với N = 3000"},
            ],
            edge_case_hints=[
                "Toàn số âm — Input: -5 -2 -9 → Output: -2",
                "1 phần tử âm — Input: -7 → Output: -7",
            ],
            hint_outline={
                "concept": ["Tại vị trí i, tổng mảng con kết thúc tại i nên nối tiếp trước đó hay bắt đầu lại từ nums[i]?"],
                "algorithm": ["Duy trì cur = max(x, cur + x) và best = max(best, cur)."],
                "debug": ["Nếu mảng toàn số âm, giá trị khởi tạo best = 0 sẽ sai; cần khởi tạo bằng nums[0]."],
            },
        ),
        dict(
            id=TASK5_ID,
            title="Chọn dãy không kề có tổng lớn nhất (House Robber)",
            slug="house-robber",
            category="Quy hoạch động (Dynamic Programming)",
            difficulty="Medium",
            function_name="house_robber",
            description=(
                "Cho dãy số nguyên không âm `nums` biểu diễn giá trị tại mỗi ô. "
                "Bạn không thể chọn hai phần tử đứng kề nhau. Hãy tính tổng giá trị lớn nhất có thể chọn được.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Một dòng duy nhất chứa dãy số nguyên không âm `nums` cách nhau bởi dấu cách.\n\n"
                "**Ví dụ:**\n"
                "- Input: `2 7 9 3 1`\n"
                "- Output: `12` (chọn `2 + 9 + 1`)"
            ),
            input_format="nums: List[int] — 1 dòng chứa dãy số nguyên",
            output_format="int (tổng lớn nhất)",
            constraints="1 <= len(nums) <= 10^4; 0 <= nums[i] <= 10^4",
            boilerplate_code=(
                "def house_robber(nums: list) -> int:\n"
                "    # TODO: Cài đặt quy hoạch động O(N)\n"
                "    pass\n"
            ),
            reference_solution=(
                "def house_robber(nums: list) -> int:\n"
                "    prev2, prev1 = 0, 0\n"
                "    for x in nums:\n"
                "        prev2, prev1 = prev1, max(prev1, prev2 + x)\n"
                "    return prev1\n"
            ),
            standard_test_cases=[
                {"input_args": {"nums": [1, 2, 3, 1]}, "expected_output": 4, "edge_description": "Mẫu chuẩn: 1 + 3 = 4"},
                {"input_args": {"nums": [2, 7, 9, 3, 1]}, "expected_output": 12, "edge_description": "Mẫu chuẩn: 2 + 9 + 1 = 12"},
                {"input_args": {"nums": [5]}, "expected_output": 5, "hidden": True, "edge_description": "Ẩn: 1 phần tử"},
                {"input_args": {"nums": [2, 1, 1, 2]}, "expected_output": 4, "hidden": True, "edge_description": "Ẩn: Chọn hai đầu mút"},
            ],
            edge_case_hints=[
                "1 phần tử — Input: 10 → Output: 10",
                "Toàn số 0 — Input: 0 0 0 → Output: 0",
            ],
            hint_outline={
                "concept": ["Tại vị trí i, bạn có 2 lựa chọn: bỏ qua i (giữ dp[i-1]) hoặc chọn i (cộng dp[i-2] + nums[i])."],
                "algorithm": ["Duy trì 2 biến prev2, prev1 và cập nhật tuần tự trong 1 vòng lặp."],
                "debug": ["Thử trường hợp nums = [2, 1, 1, 2], đáp án phải là 4 chứ không phải 3."],
            },
        ),
        dict(
            id=TASK6_ID,
            title="Đếm mảng con có tổng bằng K (Subarray Sum Equals K)",
            slug="subarray-sum-equals-k",
            category="Mảng cộng dồn & Hash Map",
            difficulty="Medium",
            function_name="subarray_sum",
            description=(
                "Cho dãy số nguyên `nums` (có thể chứa số âm và số 0) và số nguyên `k`. "
                "Hãy đếm tổng số đoạn con liên tiếp trong `nums` có tổng các phần tử đúng bằng `k`.\n\n"
                "**Dữ liệu vào (khi nhập Test Biên):**\n"
                "- Dòng 1: Dãy số nguyên `nums` cách nhau bởi dấu cách.\n"
                "- Dòng 2: Số nguyên `k`.\n\n"
                "**Ví dụ:**\n"
                "- Input:\n```\n1 2 3\n3\n```\n"
                "- Output: `2` (các đoạn `[1, 2]` và `[3]`)\n\n"
                "**Ràng buộc Sư phạm:**\n"
                "- Độ phức tạp thời gian mong đợi: O(N) dùng Prefix Sum + Hash Map."
            ),
            input_format="nums: List[int], k: int — Dòng 1: dãy nums; Dòng 2: k",
            output_format="int (số lượng mảng con)",
            constraints="1 <= len(nums) <= 10^4; -1000 <= nums[i] <= 1000",
            boilerplate_code=(
                "def subarray_sum(nums: list, k: int) -> int:\n"
                "    # TODO: Cài đặt Prefix Sum + Hash Map O(N)\n"
                "    pass\n"
            ),
            reference_solution=(
                "def subarray_sum(nums: list, k: int) -> int:\n"
                "    cnt = {0: 1}\n"
                "    cur = ans = 0\n"
                "    for x in nums:\n"
                "        cur += x\n"
                "        ans += cnt.get(cur - k, 0)\n"
                "        cnt[cur] = cnt.get(cur, 0) + 1\n"
                "    return ans\n"
            ),
            standard_test_cases=[
                {"input_args": {"nums": [1, 1, 1], "k": 2}, "expected_output": 2, "edge_description": "Mẫu chuẩn"},
                {"input_args": {"nums": [1, 2, 3], "k": 3}, "expected_output": 2, "edge_description": "Mẫu chuẩn: [1,2] và [3]"},
                {"input_args": {"nums": [1, -1, 0], "k": 0}, "expected_output": 3, "hidden": True, "edge_description": "Ẩn: Có số âm và số 0"},
                {"input_args": {"nums": [0, 0, 0], "k": 0}, "expected_output": 6, "hidden": True, "edge_description": "Ẩn: Toàn số 0"},
            ],
            edge_case_hints=[
                "Có số âm — Dòng 1: -1 -1 1 | Dòng 2: 0 → Output: 1",
                "1 phần tử bằng k — Dòng 1: 5 | Dòng 2: 5 → Output: 1",
            ],
            hint_outline={
                "concept": ["Nếu tổng tiền tố tại j là S[j] và tại i là S[i], khi nào đoạn (i..j] có tổng bằng k?"],
                "algorithm": ["Lưu tần suất xuất hiện của các tổng tiền tố vào bảng băm, khởi tạo {0: 1}."],
                "debug": ["Đừng quên khởi tạo cnt[0] = 1 để đếm cả các mảng con bắt đầu từ chỉ số 0."],
            },
        ),
        dict(
            id=TASK7_ID,
            title="Tổng dãy số nguyên – Lập trình Thi đấu (STDIN/STDOUT)",
            slug="cp-array-sum-stdio",
            category="Lập trình Thi đấu (STDIN/STDOUT)",
            difficulty="Easy",
            io_mode="stdio",
            function_name="main",
            description=(
                "Bài toán chuẩn **Lập trình Thi đấu (nhập/xuất chuẩn STDIN/STDOUT)**.\n\n"
                "Cho số nguyên `N` ở dòng đầu tiên, và `N` số nguyên `a_1, a_2, ..., a_N` ở dòng thứ hai (cách nhau bởi dấu cách).\n"
                "Hãy tính và in ra màn hình **tổng** của `N` số nguyên đó.\n\n"
                "**Ví dụ Input:**\n"
                "```\n4\n1 2 3 4\n```\n"
                "**Ví dụ Output:**\n"
                "```\n10\n```"
            ),
            input_format="stdin: Dòng 1 gồm N; Dòng 2 gồm N số nguyên",
            output_format="stdout: Một số nguyên là tổng dãy số",
            constraints="0 <= N <= 10^5; -10^9 <= a_i <= 10^9",
            boilerplate_code=(
                "import sys\n\n"
                "def solve():\n"
                "    data = sys.stdin.read().split()\n"
                "    if not data:\n"
                "        return\n"
                "    n = int(data[0])\n"
                "    # TODO: Đọc n số tiếp theo và in ra tổng\n"
                "    print(0)\n\n"
                "if __name__ == '__main__':\n"
                "    solve()\n"
            ),
            reference_solution=(
                "import sys\n"
                "data = sys.stdin.read().split()\n"
                "if data:\n"
                "    n = int(data[0])\n"
                "    print(sum(int(x) for x in data[1:1 + n]))\n"
                "else:\n"
                "    print(0)\n"
            ),
            standard_test_cases=[
                {"input_args": {"stdin": "4\n1 2 3 4"}, "expected_output": "10", "edge_description": "Mẫu chuẩn"},
                {"input_args": {"stdin": "5\n-2 0 5 -3 10"}, "expected_output": "10", "edge_description": "Mẫu có số âm và số 0"},
                {"input_args": {"stdin": "0\n"}, "expected_output": "0", "hidden": True, "edge_description": "Ẩn: Dãy rỗng N=0"},
                {"input_args": {"stdin": "1\n-1000000000"}, "expected_output": "-1000000000", "hidden": True, "edge_description": "Ẩn: 1 phần tử âm lớn"},
            ],
            edge_case_hints=[
                "Dãy rỗng N = 0 -> Output: 0",
                "Dãy toàn số âm: 3\\n-5 -10 -15 -> Output: -30",
            ],
            hint_outline={
                "concept": ["Đọc toàn bộ token từ stdin giúp không bị lỗi khi có khoảng trắng thừa hoặc xuống dòng."],
                "algorithm": ["Lấy phần tử đầu làm N, cộng N phần tử tiếp theo (dùng kiểu 64-bit trong C++/Java)."],
                "debug": ["Kiểm tra trường hợp N = 0 hoặc giá trị vượt quá giới hạn int 32-bit."],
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
