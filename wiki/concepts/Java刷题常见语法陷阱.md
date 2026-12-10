---
title: "Java刷题常见语法陷阱"
type: concept
tags:
  - java
  - syntax
  - collection
  - 刷题
sources:
  - "[[raw/antigravity/2026-12-10-1053-DESKTOP-4VF7GT4-Java刷题语法避坑-String增强for与List遍历删除]]"
updated: 2026-12-10
---

# Java 刷题常见语法陷阱

## 一、`for (char ch : str)` 编译报错

### 报错原因
```java
// ❌ 编译报错：Can only iterate over an array or an instance of java.lang.Iterable
for (char ch : str) { ... }
```
Java 的增强 `for` 循环（for-each）**仅支持数组或实现了 `java.lang.Iterable` 接口的类型**。`String` 实现的是 `CharSequence` 而非 `Iterable`，因此不能直接用增强 `for` 遍历。

### 正确写法

| 写法 | 代码示例 | 额外空间 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **转字符数组（简洁）** | `for (char ch : str.toCharArray()) { ... }` | $O(n)$ | 不需要下标、追求代码简洁 |
| **下标 `charAt`（零拷贝）** | `for (int i = 0; i < str.length(); i++) { char ch = str.charAt(i); }` | $O(1)$ | 需要下标 `i`、或高频循环省内存 |
| **原地替换字符** | `char[] arr = str.toCharArray(); arr[i] = c; String next = new String(arr);` | $O(n)$ | 状态图转移（如 [[广度优先搜索]] 中的单词接龙 / 转盘锁） |

---

## 二、`List` 遍历时满足条件删除元素报错与漏删

### 常见错误与底层原因

1. **增强 `for` 中直接 `list.remove(...)` → `ConcurrentModificationException`**
   ```java
   // ❌ 运行时抛 java.util.ConcurrentModificationException
   for (String s : list) {
       if (s.equals("target")) list.remove(s);
   }
   ```
   - **Fail-Fast 机制**：增强 `for` 底层通过 `Iterator` 遍历；调用 `list.remove()` 会修改集合的 `modCount`，导致与迭代器内部的 `expectedModCount` 不一致，下一次 `next()` 校验即抛异常。（删倒数第二个元素时虽可能巧合不报错，但会**漏检最后一个元素**，绝不可依赖。）

2. **正序下标遍历直接 `list.remove(i)` → 漏删连续元素**
   ```java
   // ❌ 删掉下标 i 后，右侧元素整体左移，下一轮 i++ 会跳过紧邻元素
   for (int i = 0; i < list.size(); i++) {
       if (list.get(i) == 0) list.remove(i);
   }
   ```

3. **`List<Integer>` 重载陷阱：按下标删 vs 按值删**
   ```java
   list.remove(1);                  // ⚠️ 调用 remove(int index)，删除下标 1！
   list.remove(Integer.valueOf(1)); // ✅ 调用 remove(Object o)，按值删除元素 1
   ```

### 正确写法（按推荐顺序）

#### 1. `list.removeIf(...)`（JDK 8+ 首选，$O(n)$ 高效）
```java
list.removeIf(x -> x == 0);
```
`ArrayList.removeIf` 内部采用单趟原地前移覆盖，时间复杂度 $O(n)$，不会像循环内多次 `remove` 那样退化为 $O(n^2)$。

#### 2. `Iterator` 迭代器安全删除（删前需复杂逻辑时首选）
```java
Iterator<Integer> it = list.iterator();
while (it.hasNext()) {
    Integer val = it.next();
    if (val == 0) {
        it.remove(); // 必须调 it.remove()，且前一步必须已调 it.next()
    }
}
```

#### 3. 倒序下标遍历（直观、无需迭代器）
```java
for (int i = list.size() - 1; i >= 0; i--) {
    if (list.get(i) == 0) {
        list.remove(i); // 仅影响右侧已遍历区域，左侧未遍历下标不变
    }
}
```
> 注意：对 `ArrayList` 每次 `remove(i)` 仍可能触发数组拷贝，最坏复杂度 $O(n^2)$。

#### 4. 正序遍历 + 手动 `i--` / 新建集合过滤
```java
// 方式 A：正序删后回退下标（容易漏写，不如 removeIf / 倒序安全）
for (int i = 0; i < list.size(); i++) {
    if (list.get(i) == 0) {
        list.remove(i);
        i--;
    }
}

// 方式 B：新建列表收集保留项（O(n)，无副作用）
List<Integer> kept = new ArrayList<>();
for (Integer x : list) {
    if (x != 0) kept.add(x);
}
```

## 关联页面

- 所属主题：[[算法与数据结构]]
- 典型应用场景：[[广度优先搜索]]

## 参考来源

- [[raw/antigravity/2026-12-10-1053-DESKTOP-4VF7GT4-Java刷题语法避坑-String增强for与List遍历删除]]
