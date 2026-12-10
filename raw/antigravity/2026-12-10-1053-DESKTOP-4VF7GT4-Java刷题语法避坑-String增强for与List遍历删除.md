---
title: "Java刷题语法避坑 String增强for与List遍历删除"
type: raw
source_type: antigravity-capture
source_machine: "DESKTOP-4VF7GT4"
source_project: "algorithm-notes"
source_files: []
captured: 2026-12-10
tags:
  - antigravity
  - java
  - syntax
  - collection
  - 刷题
---

# Java 刷题高频语法避坑：String 增强 for 遍历与 List 遍历删除元素

## 一、`for (char ch : str)` 编译报错

### 1. 错误现象与根本原因
在 Java 中直接写：
```java
String str = "hello";
// ❌ 编译报错：Can only iterate over an array or an instance of java.lang.Iterable
for (char ch : str) {
    ...
}
```
- **原因**：Java 的增强 `for` 循环（for-each）在语法上**只支持数组（Array）或实现了 `java.lang.Iterable` 接口的类型**。
- `String` 既不是数组，也没有实现 `Iterable` 接口（它实现的是 `CharSequence`），因此无法直接用于 for-each。

### 2. 正确写法与场景选型

| 写法 | 代码示例 | 额外空间 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **转为字符数组（最简洁）** | `for (char ch : str.toCharArray()) { ... }` | $O(n)$（复制一份 `char[]`） | 不需要索引、代码简洁优先的刷题场景 |
| **下标遍历 `charAt`（零拷贝）** | `for (int i = 0; i < str.length(); i++) { char ch = str.charAt(i); }` | $O(1)$ | 需要索引 `i`、或对内存/GC 敏感的高频循环 |
| **原地改字符（状态转移）** | `char[] arr = str.toCharArray(); arr[i] = 'a'; String next = new String(arr);` | $O(n)$ | BFS 状态图（如单词接龙、转盘锁）逐位替换字符 |

---

## 二、`List` 遍历时满足条件删除元素报错与漏删

### 1. 常见错误写法与底层机制

#### 错误 1：增强 `for` 循环中直接调用 `list.remove(...)` → 抛出 `ConcurrentModificationException`
```java
// ❌ 运行时报错：java.util.ConcurrentModificationException
for (String s : list) {
    if (s.equals("target")) {
        list.remove(s);
    }
}
```
- **原因（Fail-Fast 机制）**：增强 `for` 底层依赖 `Iterator` 遍历。直接调用 `list.remove()` 会让集合的结构修改计数器 `modCount++`，但迭代器的 `expectedModCount` 未同步更新；下次 `it.next()` 校验 `modCount != expectedModCount` 时立即抛出 `ConcurrentModificationException`。（注：唯一巧合不报错的是删除倒数第二个元素导致 `cursor == size` 提前退出，反而会**漏检最后一个元素**，绝不可依赖！）

#### 错误 2：正序下标遍历直接 `list.remove(i)` → **漏删相邻元素**
```java
// ❌ 逻辑 Bug：当存在连续两个待删元素时，第二个会被跳过！
for (int i = 0; i < list.size(); i++) {
    if (list.get(i) == 0) {
        list.remove(i); // 删除后右侧元素整体左移，下一轮 i++ 会跳过紧邻元素
    }
}
```

#### 错误 3：`List<Integer>` 按值删除与按下标删除重载冲突
```java
List<Integer> list = new ArrayList<>(List.of(10, 20, 30));
list.remove(1);                  // ⚠️ 匹配 remove(int index)，删除的是下标 1（即 20），不是值为 1 的元素！
list.remove(Integer.valueOf(1)); // ✅ 匹配 remove(Object o)，按值删除元素 1
```

---

### 2. 五种正确写法对比（Java）

#### 写法 1：`list.removeIf(...)`（JDK 8+ 最推荐）
```java
list.removeIf(x -> x == 0);
```
- **优点**：代码最简洁、无并发修改异常；且 `ArrayList.removeIf` 内部采用单趟双指针原地前移重写，**时间复杂度为 $O(n)$**（远优于循环内多次 `remove` 导致的 $O(n^2)$ 反复 `System.arraycopy`）。

#### 写法 2：`Iterator` 迭代器安全删除（需要复杂逻辑时首选）
```java
Iterator<Integer> it = list.iterator();
while (it.hasNext()) {
    Integer val = it.next();
    if (val == 0) {
        it.remove(); // 必须调用 it.remove()，不能调用 list.remove()
    }
}
```
- **注意**：`it.remove()` 同步更新 `expectedModCount`，不会触发 `ConcurrentModificationException`；且每次 `it.remove()` 前必须先调用一次 `it.next()`，不能连续两次 `it.remove()`。

#### 写法 3：倒序下标遍历（直观、无需迭代器）
```java
for (int i = list.size() - 1; i >= 0; i--) {
    if (list.get(i) == 0) {
        list.remove(i);
    }
}
```
- **原理**：删除下标 `i` 只会导致右侧（已遍历过的）元素左移，左侧未遍历元素的下标不受影响，绝不会漏删。
- **注意**：对 `ArrayList` 每次 `remove(i)` 仍可能触发数组拷贝，最坏时间复杂度为 $O(n^2)$。

#### 写法 4：正序下标遍历 + 手动 `i--`
```java
for (int i = 0; i < list.size(); i++) {
    if (list.get(i) == 0) {
        list.remove(i);
        i--; // 抵消本轮循环末尾的 i++
    }
}
```
- 可行但容易漏写 `i--`，一般优先选 `removeIf` 或倒序遍历。

#### 写法 5：新建集合 / 原地快慢指针收集保留项（追求极致性能且不改原引用时）
```java
List<Integer> kept = new ArrayList<>();
for (Integer x : list) {
    if (x != 0) kept.add(x);
}
```
- 时间复杂度 $O(n)$，逻辑完全无副作用。

---

### 3. 刷题速选建议
- 仅按条件过滤删除 → **直接 `list.removeIf(...)`**（简洁 + $O(n)$）。
- 删除前后还需做状态更新 / 统计 → **`Iterator` + `it.remove()`**。
- 刷题图省事且数据量小（或需用索引） → **倒序 `for (int i = list.size() - 1; i >= 0; i--)`**。
- `List<Integer>` 按值删一定写 **`Integer.valueOf(x)`**。
