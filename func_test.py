def swap(arr):
    tmp = arr[0]
    arr[0] = arr[3]
    arr[3] = tmp

print("Before swap:")
arr = [1, 2, 3, 4]
for x in arr:
    print(x)

swap(arr)

print("After swap:")
for x in arr:
    print(x)
