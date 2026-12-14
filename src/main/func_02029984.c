// The card database (include/card.h), part 2 of 3: removing a record from the cache. See
// func_02029744.c for why the file is split.
#pragma thumb on

#include "card.h"
#include "mi.h"

// Removes `id` from the cache and from the tree.
void func_02029984(s16 id) {
    s16 index = data_02121a5c.root;
    CardCacheNode *node = func_02029930(&index, id);
    CardCacheNode *parent;
    CardCacheNode *pred;
    CardCacheNode *child;

    if (node == NULL) {
        return;
    }
    MI_CpuFill8(&data_02121a5c.cache[node->slot], 0xFF, sizeof(CardProp));
    if (node->left == -1 && node->right == -1) {
        if (node->parent != -1) {
            parent = &data_02121a5c.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = -1;
            } else if (parent->right == node->slot) {
                parent->right = -1;
            }
        } else {
            data_02121a5c.root = 0;
        }
        MI_CpuFill8(&data_02121a5c.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else if (node->left != -1 && node->right != -1) {
        // Replace it with the largest node of its left subtree.
        pred = &data_02121a5c.nodes[node->left];
        while (pred->right != -1) {
            pred = &data_02121a5c.nodes[pred->right];
        }
        parent = &data_02121a5c.nodes[pred->parent];
        if (parent->left == pred->slot) {
            if (pred->left != -1) {
                child = &data_02121a5c.nodes[pred->left];
                parent->left = child->slot;
                child->parent = parent->slot;
            } else {
                parent->left = -1;
            }
        } else if (parent->right == pred->slot) {
            if (pred->left != -1) {
                child = &data_02121a5c.nodes[pred->left];
                parent->right = child->slot;
                child->parent = parent->slot;
            } else {
                parent->right = -1;
            }
        }
        pred->left = node->left;
        pred->right = node->right;
        pred->parent = node->parent;
        if (node->parent != -1) {
            parent = &data_02121a5c.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = pred->slot;
            } else if (parent->right == node->slot) {
                parent->right = pred->slot;
            }
        } else {
            data_02121a5c.root = pred->slot;
        }
        if (node->left != -1) {
            data_02121a5c.nodes[node->left].parent = pred->slot;
        }
        if (node->right != -1) {
            data_02121a5c.nodes[node->right].parent = pred->slot;
        }
        MI_CpuFill8(&data_02121a5c.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else {
        s16 childIndex = node->left != -1 ? node->left : node->right;

        child = &data_02121a5c.nodes[childIndex];
        if (node->parent != -1) {
            parent = &data_02121a5c.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = childIndex;
            } else if (parent->right == node->slot) {
                parent->right = childIndex;
            }
            child->parent = parent->slot;
        } else {
            child->parent = -1;
            data_02121a5c.root = child->slot;
        }
        MI_CpuFill8(&data_02121a5c.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    }
}
