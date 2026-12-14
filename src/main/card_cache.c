// The card database (include/card.h), part 2 of 5: removing a record from the cache. See
// card_load.c for why the file is split.
#pragma thumb on

#include "card.h"
#include "mi.h"

// Removes `id` from the cache and from the tree.
void CardCache_Remove(s16 id) {
    s16 index = sCardDb.root;
    CardCacheNode *node = CardCache_FindNode(&index, id);
    CardCacheNode *parent;
    CardCacheNode *pred;
    CardCacheNode *child;

    if (node == NULL) {
        return;
    }
    MI_CpuFill8(&sCardDb.cache[node->slot], 0xFF, sizeof(CardProp));
    if (node->left == -1 && node->right == -1) {
        if (node->parent != -1) {
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = -1;
            } else if (parent->right == node->slot) {
                parent->right = -1;
            }
        } else {
            sCardDb.root = 0;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else if (node->left != -1 && node->right != -1) {
        // Replace it with the largest node of its left subtree.
        pred = &sCardDb.nodes[node->left];
        while (pred->right != -1) {
            pred = &sCardDb.nodes[pred->right];
        }
        parent = &sCardDb.nodes[pred->parent];
        if (parent->left == pred->slot) {
            if (pred->left != -1) {
                child = &sCardDb.nodes[pred->left];
                parent->left = child->slot;
                child->parent = parent->slot;
            } else {
                parent->left = -1;
            }
        } else if (parent->right == pred->slot) {
            if (pred->left != -1) {
                child = &sCardDb.nodes[pred->left];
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
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = pred->slot;
            } else if (parent->right == node->slot) {
                parent->right = pred->slot;
            }
        } else {
            sCardDb.root = pred->slot;
        }
        if (node->left != -1) {
            sCardDb.nodes[node->left].parent = pred->slot;
        }
        if (node->right != -1) {
            sCardDb.nodes[node->right].parent = pred->slot;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else {
        s16 childIndex = node->left != -1 ? node->left : node->right;

        child = &sCardDb.nodes[childIndex];
        if (node->parent != -1) {
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = childIndex;
            } else if (parent->right == node->slot) {
                parent->right = childIndex;
            }
            child->parent = parent->slot;
        } else {
            child->parent = -1;
            sCardDb.root = child->slot;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    }
}
