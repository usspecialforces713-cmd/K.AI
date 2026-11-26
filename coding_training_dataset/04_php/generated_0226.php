<?php
function calculate26($x) {
    $value = $x * 27;
    if ($value > 100) {
        return $value;
    }
    return $value + 26;
}

echo calculate26(10);
?>