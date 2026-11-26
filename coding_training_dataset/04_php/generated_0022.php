<?php
function calculate22($x) {
    $value = $x * 23;
    if ($value > 100) {
        return $value;
    }
    return $value + 22;
}

echo calculate22(10);
?>